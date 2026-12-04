"""`PostgresQueue` — the real `tibyan.ports.queue.Queue` implementation over
`ops.jobs` (Analysis/Detailed Analysis 3.txt §4.6). No Redis, no SQLite —
PostgreSQL itself is the queue, exactly as CLAUDE.md requires.

Two properties this module exists to prove, both with real concurrent
PostgreSQL integration tests (`apps/api/tests/db/test_queue_concurrency.py`),
never by code review alone:

1. **Claim-without-double-processing.** `claim()` is the literal query from
   §4.6 ("الاستعلام الأساسي"): a `SELECT ... FOR UPDATE SKIP LOCKED`
   CTE feeding an `UPDATE`. Two workers racing against the same queued row
   can never both receive it — PostgreSQL's row-level lock plus
   `SKIP LOCKED` means the loser's `SELECT` simply does not see the row at
   all while it is locked, rather than blocking and then claiming a stale
   copy.
2. **Wake-up without a bare polling loop.** `wait_for_notification()` uses
   `LISTEN tibyan_jobs` (the trigger `ops.notify_job()` fires `NOTIFY` on
   every `INSERT INTO ops.jobs`, already built in B3's `0005_ops.sql`) via
   psycopg3's `Connection.notifies()` generator, which blocks on the
   socket (`select()`/`poll()` under the hood) rather than re-querying on a
   fixed interval. §4.6 calls for `LISTEN` "مع استطلاع احتياطي كل 5 ثوانٍ"
   (a *backup* poll, not the primary mechanism) — the backup poll belongs
   to the caller (a worker loop), not to this port method itself.

Fencing (§4.6 "الإنهاء `UPDATE … WHERE job_id=$1 AND locked_by=$2 AND
attempts=$3`"): `heartbeat`/`complete`/`fail` all condition their `UPDATE`
on `locked_by = worker_id`, so a worker whose lease already expired and was
reassigned by the reaper cannot silently finish a job that is no longer
its own — the `UPDATE` simply matches zero rows and the method returns
`False`.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Json

from tibyan.ports.queue import EnqueueRequest, JobRecord


def _to_record(row: dict[str, Any]) -> JobRecord:
    return JobRecord(
        job_id=str(row["job_id"]),
        audit_id=str(row["audit_id"]) if row.get("audit_id") is not None else None,
        queue=row["queue"],
        stage=row["stage"],
        pool=row["pool"],
        group_key=row.get("group_key"),
        status=row["status"],
        priority=row["priority"],
        payload=row["payload"] if isinstance(row["payload"], dict) else json.loads(row["payload"]),
        attempts=row["attempts"],
        max_attempts=row["max_attempts"],
        locked_by=row.get("locked_by"),
        lease_expires_at=row.get("lease_expires_at"),
        idempotency_key=row.get("idempotency_key"),
        created=bool(row.get("_created", True)),
    )


@dataclass
class PostgresQueue:
    """Stateless wrapper: every method takes the `psycopg.Connection` it
    should run on (callers own transaction boundaries — the atomic
    "complete in one transaction" rule from §4.6 is the *caller's*
    responsibility, e.g. `tibyan.worker.pipeline.on_stage_complete`, which
    wraps a `complete()` call and the DAG-join enqueue in one `with
    conn.transaction():` block).
    """

    def enqueue(self, conn: psycopg.Connection, request: EnqueueRequest) -> JobRecord:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                INSERT INTO ops.jobs
                  (audit_id, queue, stage, pool, group_key, priority, payload,
                   max_attempts, idempotency_key, run_after)
                VALUES (%(audit_id)s, %(queue)s, %(stage)s, %(pool)s, %(group_key)s,
                        %(priority)s, %(payload)s, %(max_attempts)s, %(idempotency_key)s,
                        COALESCE(%(run_after)s, now()))
                ON CONFLICT (idempotency_key) DO NOTHING
                RETURNING *, true AS _created
                """,
                {
                    "audit_id": request.audit_id,
                    "queue": request.queue,
                    "stage": request.stage,
                    "pool": request.pool,
                    "group_key": request.group_key,
                    "priority": request.priority,
                    "payload": Json(request.payload),
                    "max_attempts": request.max_attempts,
                    "idempotency_key": request.idempotency_key,
                    "run_after": request.run_after,
                },
            )
            row = cur.fetchone()
            if row is not None:
                return _to_record(row)
            # Conflict: the idempotency key already exists. Fetch the
            # existing row rather than raising — enqueue() is specified as
            # idempotent, not as "insert or error".
            cur.execute(
                "SELECT *, false AS _created FROM ops.jobs WHERE idempotency_key = %s",
                (request.idempotency_key,),
            )
            existing = cur.fetchone()
            assert existing is not None  # the UNIQUE constraint guarantees this
            return _to_record(existing)

    def claim(
        self,
        conn: psycopg.Connection,
        *,
        queue: str,
        pools: tuple[str, ...],
        worker_id: str,
        lease_seconds: float,
    ) -> JobRecord | None:
        # The literal §4.6 query: a FOR UPDATE SKIP LOCKED CTE feeding the
        # claiming UPDATE, in one statement so the lock is held for the
        # shortest possible window.
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                WITH next AS (
                  SELECT job_id FROM ops.jobs
                  WHERE status = 'queued' AND queue = %(queue)s
                    AND pool = ANY(%(pools)s) AND run_after <= now()
                  ORDER BY priority, run_after, job_id
                  FOR UPDATE SKIP LOCKED LIMIT 1)
                UPDATE ops.jobs j
                SET status = 'running', attempts = j.attempts + 1, locked_by = %(worker_id)s,
                    locked_at = now(), lease_expires_at = now() + %(lease)s * interval '1 second'
                FROM next WHERE j.job_id = next.job_id
                RETURNING j.*, true AS _created
                """,
                {
                    "queue": queue,
                    "pools": list(pools),
                    "worker_id": worker_id,
                    "lease": lease_seconds,
                },
            )
            row = cur.fetchone()
            return _to_record(row) if row is not None else None

    def heartbeat(
        self, conn: psycopg.Connection, *, job_id: str, worker_id: str, lease_seconds: float
    ) -> bool:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE ops.jobs
                SET lease_expires_at = now() + %(lease)s * interval '1 second'
                WHERE job_id = %(job_id)s AND locked_by = %(worker_id)s AND status = 'running'
                """,
                {"job_id": job_id, "worker_id": worker_id, "lease": lease_seconds},
            )
            return cur.rowcount == 1

    def complete(
        self,
        conn: psycopg.Connection,
        *,
        job_id: str,
        worker_id: str,
        result_ref: dict[str, Any] | None = None,
    ) -> bool:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE ops.jobs
                SET status = 'succeeded', finished_at = now(), result_ref = %(result_ref)s,
                    locked_by = NULL, locked_at = NULL, lease_expires_at = NULL
                WHERE job_id = %(job_id)s AND locked_by = %(worker_id)s AND status = 'running'
                """,
                {
                    "job_id": job_id,
                    "worker_id": worker_id,
                    "result_ref": Json(result_ref) if result_ref is not None else None,
                },
            )
            return cur.rowcount == 1

    def fail(
        self,
        conn: psycopg.Connection,
        *,
        job_id: str,
        worker_id: str,
        error: dict[str, Any],
        retry: bool,
    ) -> bool:
        with conn.cursor() as cur:
            if retry:
                cur.execute(
                    """
                    UPDATE ops.jobs
                    SET status = CASE WHEN attempts >= max_attempts THEN 'dead' ELSE 'queued' END,
                        locked_by = NULL, locked_at = NULL, lease_expires_at = NULL,
                        last_error = %(error)s,
                        run_after = now() + (least(power(2, attempts), 60) * interval '1 second')
                    WHERE job_id = %(job_id)s AND locked_by = %(worker_id)s AND status = 'running'
                    """,
                    {"job_id": job_id, "worker_id": worker_id, "error": Json(error)},
                )
            else:
                cur.execute(
                    """
                    UPDATE ops.jobs
                    SET status = 'failed', finished_at = now(), last_error = %(error)s,
                        locked_by = NULL, locked_at = NULL, lease_expires_at = NULL
                    WHERE job_id = %(job_id)s AND locked_by = %(worker_id)s AND status = 'running'
                    """,
                    {"job_id": job_id, "worker_id": worker_id, "error": Json(error)},
                )
            return cur.rowcount == 1

    def reap_expired_leases(self, conn: psycopg.Connection) -> int:
        """§4.6's reaper: a lease that expired without a heartbeat goes back
        to `queued` (if attempts remain) or `dead` otherwise. Intended to be
        called periodically under `pg_try_advisory_lock` by exactly one
        worker at a time (the caller's responsibility — this method itself
        is just the SQL, real but reusable from any caller).
        """
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE ops.jobs
                SET status = CASE WHEN attempts >= max_attempts THEN 'dead' ELSE 'queued' END
                        ::ops.job_status,
                    locked_by = NULL, locked_at = NULL, lease_expires_at = NULL,
                    last_error = '{"code": "lease_expired"}'::jsonb
                WHERE status = 'running' AND lease_expires_at < now()
                """
            )
            return cur.rowcount


def listen(conn: psycopg.Connection, channel: str) -> None:
    """`LISTEN <channel>` on `conn`. Call once on a dedicated, non-pooled,
    autocommit connection before `wait_for_notification`.
    """
    conn.execute(f"LISTEN {channel}")  # noqa: S608 - channel is a fixed literal, never user input


def wait_for_notification(conn: psycopg.Connection, *, timeout: float) -> bool:
    """Block (via the socket, not a query loop) until a `NOTIFY` arrives on
    a channel this connection is `LISTEN`ing on, or `timeout` seconds pass.
    Returns `True` if woken by a real notification, `False` on timeout —
    the two outcomes a caller must be able to tell apart to prove this is
    event-driven wake-up and not disguised polling.
    """
    gen = conn.notifies(timeout=timeout, stop_after=1)
    for _notify in gen:
        return True
    return False


__all__ = ["PostgresQueue", "listen", "wait_for_notification"]
