"""The worker-side drain loop for `queue='pipeline'` jobs — claims one job
via the real `PostgresQueue.claim()` (`FOR UPDATE SKIP LOCKED`), runs the
matching `tibyan.worker.stages.STAGE_EXECUTORS` entry, and marks the
underlying `ops.jobs` row `succeeded` (the stage executors themselves only
manage `core.audit_stages` + DAG joins, via `on_stage_complete` — the two
are deliberately separate so a worker crash between "stage side effects
applied" and "ops.jobs row marked done" is recoverable: the job is
re-claimed after its lease expires and `apply_stage_once`'s idempotency
key means the side effects are not re-applied).

A production deployment would run this as a long-lived loop using
`wait_for_notification` for wake-up (same mechanism `tibyan.adapters.
queue.postgres_queue` already proves) with a backup poll, per Analysis 3
§4.6. For this phase's tests, `drain_pipeline_queue` runs it synchronously
to a fixed point — deterministic, no background thread needed to prove
the DAG executes correctly end to end.
"""

from __future__ import annotations

import psycopg

from tibyan.adapters.queue.postgres_queue import PostgresQueue
from tibyan.worker.stages import STAGE_EXECUTORS

QUEUE = PostgresQueue()


def run_one_pipeline_job(conn: psycopg.Connection, *, worker_id: str) -> str | None:
    """Claim and run at most one `queue='pipeline'` job. Returns the stage
    name executed, or `None` if the queue was empty.
    """
    job = QUEUE.claim(conn, queue="pipeline", pools=("any",), worker_id=worker_id, lease_seconds=60)
    if job is None:
        return None
    executor = STAGE_EXECUTORS.get(job.stage)
    if executor is None or job.audit_id is None:
        QUEUE.fail(
            conn, job_id=job.job_id, worker_id=worker_id,
            error={"code": "no_executor_for_stage", "stage": job.stage}, retry=False,
        )
        return job.stage
    try:
        executor(conn, job.audit_id)
    except Exception as exc:  # noqa: BLE001 - a malformed/orphaned job must not crash the drain loop
        # A real long-lived worker (§4.6) processes a `pipeline` queue that
        # many unrelated audits share; one audit with missing prerequisite
        # rows (a stage executor's own hard precondition, e.g. "a claim
        # must already exist before `match` runs") must fail only THAT
        # job, not take down every other audit's processing in the same
        # drain pass — this is the same "no silent acceptance, but also no
        # single-job blast radius" principle B8's `fail()`/fencing already
        # applies at the queue layer, extended to the executor call itself.
        QUEUE.fail(
            conn,
            job_id=job.job_id,
            worker_id=worker_id,
            error={"code": "stage_executor_error", "stage": job.stage, "detail": str(exc)},
            retry=False,
        )
        return job.stage
    QUEUE.complete(conn, job_id=job.job_id, worker_id=worker_id, result_ref=None)
    return job.stage


def drain_pipeline_queue(
    dsn: str, *, worker_id: str = "worker-drain", max_iterations: int = 100
) -> list[str]:
    """Run `run_one_pipeline_job` to a fixed point (queue empty), each in
    its own connection/transaction so a per-stage `psycopg.transaction()`
    block inside an executor commits independently — used by tests and by
    any simple deployment that does not need real-time SSE progress.
    """
    executed: list[str] = []
    for _ in range(max_iterations):
        with psycopg.connect(dsn, autocommit=True) as conn:
            stage = run_one_pipeline_job(conn, worker_id=worker_id)
        if stage is None:
            break
        executed.append(stage)
    return executed


__all__ = ["drain_pipeline_queue", "run_one_pipeline_job"]
