"""Dev-mode worker drain loop for the 100%-local hackathon prototype
(LOCAL_RUN.md): `python -m tibyan.worker` (via `uv run python -m
tibyan.worker`) runs the real, existing `run_one_pipeline_job`
(`tibyan.worker.runner`) in a `while True` loop — claims and runs at most
one `queue='pipeline'` job per iteration, sleeping 2s whenever the queue is
empty. No new processing logic: this only calls the real stage executors
that already exist (`tibyan.worker.stages.STAGE_EXECUTORS`) via
`run_one_pipeline_job`'s own real queue-claim/complete/fail bookkeeping.

A real long-lived deployment would use `wait_for_notification` for wake-up
instead of a fixed poll interval (`runner.py`'s own module docstring,
Analysis 3 §4.6) — out of scope for this local-only prototype task.

**B33 resilience additions** (still no new processing logic, only how
this loop survives a real Postgres restart/network blip and reaps dead
workers' abandoned jobs):

1. **Reconnect with backoff.** `psycopg.connect(...)` already ran once per
   loop iteration (good — a transient failure never poisons a long-lived
   connection), but a connection failure itself (e.g. `OperationalError`
   during a real `docker compose restart postgres`) was never caught here,
   so it crashed this whole process instead of waiting for Postgres to
   come back. Now caught, with capped exponential backoff
   (1s, 2s, 4s, ... up to `MAX_RECONNECT_BACKOFF_SECONDS`), logged once per
   attempt (never silent, never a stack trace to stdout).
2. **Lease reaper.** `PostgresQueue.reap_expired_leases` (`adapters/queue/
   postgres_queue.py`) existed with zero callers — a job whose worker died
   mid-run (no heartbeat, lease expired) stayed `running` forever,
   permanently stuck. Called here every `REAP_INTERVAL_SECONDS`, guarded by
   a real `pg_try_advisory_lock` (a fixed, arbitrary 64-bit key) so that
   when several `worker` processes run at once (this project's own
   multi-admin use case), only one of them actually reaps in a given
   window — the others see the lock held and skip, no double-reaping race.
"""

from __future__ import annotations

import os
import time

import psycopg

from tibyan.adapters.queue.postgres_queue import PostgresQueue
from tibyan.worker.pipeline import sweep_stuck_audits
from tibyan.worker.runner import run_one_pipeline_job

POLL_SLEEP_SECONDS = 2.0
REAP_INTERVAL_SECONDS = 15.0
MAX_RECONNECT_BACKOFF_SECONDS = 30.0
# Arbitrary, fixed advisory-lock key for the lease-reaper's own mutual
# exclusion -- any 64-bit int works, this one has no other meaning.
_REAPER_ADVISORY_LOCK_KEY = 0x54494259414E3032  # "TIBYAN02" in ASCII hex


def _reap_if_due(conn: psycopg.Connection, *, last_reap: float) -> float:
    now = time.monotonic()
    if now - last_reap < REAP_INTERVAL_SECONDS:
        return last_reap
    queue = PostgresQueue()
    with conn.cursor() as cur:
        cur.execute("SELECT pg_try_advisory_lock(%s)", (_REAPER_ADVISORY_LOCK_KEY,))
        row = cur.fetchone()
        got_lock = bool(row and row[0])
    if got_lock:
        try:
            reaped = queue.reap_expired_leases(conn)
            if reaped:
                print(f"Worker: reaped {reaped} expired lease(s)", flush=True)
            swept = sweep_stuck_audits(conn)
            if swept:
                print(f"Worker: swept {len(swept)} audit(s) past their deadline", flush=True)
        finally:
            with conn.cursor() as cur:
                cur.execute("SELECT pg_advisory_unlock(%s)", (_REAPER_ADVISORY_LOCK_KEY,))
    return now


def main() -> None:
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        raise RuntimeError(
            "Set DATABASE_URL (a plain psycopg DSN, e.g. "
            "postgresql://tibyan:tibyan_dev_only_not_a_secret@localhost:5433/tibyan) "
            "before starting the worker — see .env.local / LOCAL_RUN.md."
        )
    worker_id = f"worker-local-{os.getpid()}"
    # flush=True: stdout is redirected to a log file by start-local.sh, which
    # Python block-buffers by default — without this, this one print can sit
    # unseen in the buffer for the entire lifetime of the `while True` loop.
    print("Worker يعمل", flush=True)
    backoff = 1.0
    last_reap = 0.0
    while True:
        try:
            with psycopg.connect(dsn, autocommit=True) as conn:
                backoff = 1.0
                last_reap = _reap_if_due(conn, last_reap=last_reap)
                stage = run_one_pipeline_job(conn, worker_id=worker_id)
            if stage is None:
                time.sleep(POLL_SLEEP_SECONDS)
        except psycopg.OperationalError as exc:
            print(
                f"Worker: database unreachable ({exc.__class__.__name__}), "
                f"retrying in {backoff:.0f}s",
                flush=True,
            )
            time.sleep(backoff)
            backoff = min(backoff * 2, MAX_RECONNECT_BACKOFF_SECONDS)


if __name__ == "__main__":
    main()
