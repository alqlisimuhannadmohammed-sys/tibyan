"""`Queue` port — B8 (Analysis/Detailed Analysis 3.txt §4.6: "تنفيذ رقيق خاص
(~200 سطر) وليس Procrastinate"). PostgreSQL itself is the task queue
(`ops.jobs`, `FOR UPDATE SKIP LOCKED` + `LISTEN/NOTIFY`) — CLAUDE.md bans
Redis explicitly, and §4.6's own reasoning (the scanner/renderer nodes have
no database connection at all; they only ever talk to the agent gateway)
rules out any queue library that assumes the worker itself holds a DB
connection pool shaped like a generic task queue.

Layering: this module is a `Protocol`/dataclass-only port (no I/O, no
`psycopg` import) so `tibyan.engines`/`tibyan.worker` can depend on the
*shape* of a queue without depending on PostgreSQL specifically — §4.6
itself keeps the door open to a different backend ("Procrastinate خيار
مشروع... أبقيه بديلاً قابلاً للتبديل خلف واجهة Queue في ports/"). The one
concrete implementation built in this phase is
`tibyan.adapters.queue.postgres_queue.PostgresQueue`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol, runtime_checkable

# Closed queue names (ops.jobs.queue CHECK, 0005_ops.sql) — re-declared here,
# not imported from SQL, because this module must stay I/O-free; the real
# adapter's own tests assert this tuple matches the live CHECK constraint
# byte-for-byte so the two can never silently drift.
QUEUE_NAMES: tuple[str, ...] = ("pipeline", "capture", "render", "maintenance")

# ops.job_status CHECK (0005_ops.sql).
JOB_STATUSES: tuple[str, ...] = ("queued", "running", "succeeded", "failed", "canceled", "dead")


@dataclass(frozen=True)
class JobRecord:
    """One `ops.jobs` row as handed back by `claim()`/`enqueue()` — a plain
    read-only snapshot, never a live ORM object (the adapter re-reads from
    the database on every call that needs the current state, never trusts a
    cached Python value for a fencing decision).
    """

    job_id: str
    audit_id: str | None
    queue: str
    stage: str
    pool: str
    group_key: str | None
    status: str
    priority: int
    payload: dict[str, Any]
    attempts: int
    max_attempts: int
    locked_by: str | None
    lease_expires_at: datetime | None
    idempotency_key: str | None
    created: bool = True  # False when enqueue() hit an existing idempotency_key


@dataclass(frozen=True)
class EnqueueRequest:
    queue: str
    stage: str
    payload: dict[str, Any]
    idempotency_key: str
    audit_id: str | None = None
    pool: str = "any"
    group_key: str | None = None
    priority: int = 100
    max_attempts: int = 3
    run_after: datetime | None = None


@runtime_checkable
class Queue(Protocol):
    """The one abstract shape every queue backend implements. A worker or
    scan node never talks to PostgreSQL directly through this port — the
    concrete adapter owns the connection/transaction; callers pass a
    connection-like object the adapter's own type hints make concrete.
    """

    def enqueue(self, request: EnqueueRequest) -> JobRecord:
        """Insert a new job. Idempotent on `idempotency_key`: a second call
        with the same key returns the *existing* row (`created=False`)
        rather than inserting a duplicate or raising.
        """
        ...

    def claim(
        self, *, queue: str, pools: tuple[str, ...], worker_id: str, lease_seconds: float
    ) -> JobRecord | None:
        """Atomically claim at most one queued job via
        `SELECT ... FOR UPDATE SKIP LOCKED`, or return `None` if none is
        available right now. Never blocks waiting for a row to appear —
        that is `wait_for_notification`'s job.
        """
        ...

    def heartbeat(self, *, job_id: str, worker_id: str, lease_seconds: float) -> bool:
        """Extend the lease. Returns `False` (does nothing) if `worker_id`
        no longer holds the job (fencing) — the caller must then stop work.
        """
        ...

    def complete(self, *, job_id: str, worker_id: str, result_ref: dict[str, Any] | None) -> bool:
        """Mark the job `succeeded`, fenced on `worker_id`. Returns `False`
        if the job was already completed/reassigned.
        """
        ...

    def fail(
        self, *, job_id: str, worker_id: str, error: dict[str, Any], retry: bool
    ) -> bool:
        """Mark the job `failed` (final) or back to `queued` (if `retry` and
        attempts remain), fenced on `worker_id`.
        """
        ...


class LeaseLostError(RuntimeError):
    """Raised by a caller-side helper when a fenced operation reports it no
    longer holds the job — never silently ignored (G5's "no silent
    acceptance of a stale write" applied to the queue).
    """


__all__ = [
    "JOB_STATUSES",
    "QUEUE_NAMES",
    "EnqueueRequest",
    "JobRecord",
    "LeaseLostError",
    "Queue",
]
