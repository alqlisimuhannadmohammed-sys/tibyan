"""B8 DAG orchestration — the join/idempotency/partial-failure mechanics
that sit on top of `tibyan.adapters.queue.postgres_queue.PostgresQueue` and
`tibyan.worker.dag`'s static graph.

Three properties this module exists to prove (`apps/api/tests/db/
test_pipeline_*.py`), matching the B8 task's own acceptance criteria:

1. **Idempotent stage application** (`apply_stage_once`): every stage's
   side effects are gated by `idempotency_key = "{audit_id}:{stage}"`
   (reusing `ops.jobs`'s own `UNIQUE(idempotency_key)` as the application
   ledger — no second table invented for the same concept). Calling it
   twice with the same key runs the side effect at most once.
2. **DAG join happens exactly once** (`on_stage_complete`): when two
   branches finishing "at the same time" both try to enqueue the same
   downstream stage, only one `ops.jobs` row for it is ever created — the
   same `idempotency_key` UNIQUE constraint that makes `enqueue()`
   idempotent (B8 queue adapter) makes the join atomic without an explicit
   lock, by construction, not by a race the code happens to usually win.
3. **Partial-failure routing** (`finalize_audit`): reads the accumulated
   `core.audit_stages` rows for one audit and classifies the outcome into
   exactly one of the three reachable `ref.audit_status` values this task
   asks to prove are distinguishable — `completed`, `completed_with_
   limitations`, `failed` — per Analysis 3 §4.3's own rule ("الفشل الكلي
   failed فقط عند تعذّر validate_target أو fetch_policy... أو فشل كل
   جلسات الفحص").
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import psycopg
from psycopg.types.json import Json

from tibyan.adapters.queue.postgres_queue import PostgresQueue
from tibyan.ports.queue import EnqueueRequest
from tibyan.worker.dag import (
    DEAD_END_ON_FAILURE_STAGES,
    FAN_OUT_STAGES,
    HARD_FAILURE_STAGES,
    SCANNER_STAGES,
    dependencies_of,
    downstream_candidates,
)

QUEUE = PostgresQueue()


def _emit_progress(
    conn: psycopg.Connection, audit_id: str, kind: str, data: dict[str, Any]
) -> None:
    """Append one `ops.audit_progress` row — the real SSE source B9's
    `public_api` streams from (Analysis 3 §4.7.4). `ops.notify_progress()`
    (0005_ops.sql, already built in B8) fires `NOTIFY tibyan_progress` on
    every INSERT here automatically; this function only ever appends, never
    updates (the table has no UPDATE path at all, by design — append-only).
    B8 built the table and the trigger but never had a caller that produced
    rows; this is that caller, added in B9 alongside the HTTP surface that
    first needed it, not a change to B8's own already-verified behavior.
    """
    conn.execute(
        "INSERT INTO ops.audit_progress (audit_id, kind, data) VALUES (%s, %s, %s)",
        (audit_id, kind, Json(data)),
    )

# core.audit_stages.status CHECK (0002_core.sql).
STAGE_STATUSES: tuple[str, ...] = ("pending", "running", "succeeded", "degraded", "failed")

# A stage counts as "done enough for the DAG to advance" if it reached
# either of these — `degraded` still unblocks downstream work (with a
# disclosed limitation attached), only `failed` truly blocks a dependent.
_PASSING_STATUSES = ("succeeded", "degraded")


def apply_stage_once(
    conn: psycopg.Connection, *, audit_id: str, stage: str, side_effect: Callable[[], None]
) -> bool:
    """Run `side_effect()` at most once for this `(audit_id, stage)` pair,
    using the literal idempotency key the B8 task names
    (`idempotency_key = audit_id:stage`). Returns `True` the first time
    (the effect ran), `False` on every subsequent call (already applied).
    """
    key = f"{audit_id}:{stage}"
    record = QUEUE.enqueue(
        conn,
        EnqueueRequest(
            queue="maintenance",
            stage=f"applied:{stage}",
            payload={},
            idempotency_key=f"applied:{key}",
            audit_id=audit_id,
        ),
    )
    if not record.created:
        return False
    # This row is purely an idempotency marker, never real work — mark it
    # `succeeded` immediately so a real `maintenance`-queue worker (or this
    # module's own concurrency tests) never sees it as a claimable job.
    conn.execute(
        "UPDATE ops.jobs SET status = 'succeeded', finished_at = now() WHERE job_id = %s",
        (record.job_id,),
    )
    side_effect()
    return True


def record_stage_started(conn: psycopg.Connection, audit_id: str, stage: str) -> None:
    cur = conn.execute(
        """
        INSERT INTO core.audit_stages (audit_id, stage, status, started_at)
        VALUES (%s, %s, 'running', now())
        ON CONFLICT (audit_id, stage) DO UPDATE
          SET status = 'running', started_at = COALESCE(core.audit_stages.started_at, now())
          WHERE core.audit_stages.status = 'pending'
        """,
        (audit_id, stage),
    )
    if cur.rowcount:
        _emit_progress(conn, audit_id, "stage", {"stage": stage, "status": "running"})


def record_stage_result(
    conn: psycopg.Connection,
    audit_id: str,
    stage: str,
    status: str,
    *,
    error: dict[str, Any] | None = None,
) -> bool:
    """Idempotently transition `(audit_id, stage)` to a terminal status
    (`succeeded`/`degraded`/`failed`). A second call for an already-terminal
    stage is a deliberate no-op (the `WHERE` clause matches nothing) —
    proving the second application did not re-run is this function's own
    `rowcount`, asserted directly in `test_pipeline_idempotency.py`.
    """
    if status not in ("succeeded", "degraded", "failed"):
        raise ValueError(f"{status!r} is not a terminal core.audit_stages status")
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO core.audit_stages (audit_id, stage, status, started_at, finished_at, error)
            VALUES (%(audit_id)s, %(stage)s, %(status)s, now(), now(), %(error)s)
            ON CONFLICT (audit_id, stage) DO UPDATE
              SET status = %(status)s, finished_at = now(), error = %(error)s
              WHERE core.audit_stages.status IN ('pending', 'running')
            """,
            {
                "audit_id": audit_id,
                "stage": stage,
                "status": status,
                "error": Json(error) if error is not None else None,
            },
        )
        changed = cur.rowcount == 1
    if changed:
        _emit_progress(
            conn,
            audit_id,
            "stage",
            {"stage": stage, "status": status, **({"error": error} if error else {})},
        )
    return changed


def stage_status(conn: psycopg.Connection, audit_id: str, stage: str) -> str | None:
    row = conn.execute(
        "SELECT status FROM core.audit_stages WHERE audit_id = %s AND stage = %s",
        (audit_id, stage),
    ).fetchone()
    return row[0] if row else None


def _fan_out_satisfied(conn: psycopg.Connection, audit_id: str, stage: str) -> bool | None:
    """For a fan-out stage (`run_sessions`): `True` once every expected
    sub-job has reached `succeeded`, `False` if the group can never
    complete (every sub-job is in a final failed/dead state), `None` while
    still in progress.
    """
    rows = conn.execute(
        "SELECT status, count(*) FROM ops.jobs WHERE audit_id = %s AND stage = %s GROUP BY status",
        (audit_id, stage),
    ).fetchall()
    counts = {status: n for status, n in rows}
    total = sum(counts.values())
    # B30 §2: the run_sessions fan-out's real size is a PER-AUDIT parameter
    # now (live mode's smaller "before-state-only" fan-out, `before#1`/
    # `before#2`, vs lab's larger before+after_reject one,
    # `tibyan.worker.stages.run_validate_target`) — not a single global
    # constant any more. `enqueue_run_sessions_fan_out` enqueues every
    # sub-job for an audit synchronously, atomically, exactly once
    # (`apply_stage_once`-gated), so by the time any sub-job can have
    # completed, every row for this `(audit_id, stage)` that will ever
    # exist already does: `total` IS this audit's real expected count.
    # `FAN_OUT_STAGES[stage]` is kept only as a defensive fallback for the
    # should-never-happen case of zero rows existing yet.
    expected = total if total > 0 else FAN_OUT_STAGES[stage]
    succeeded = counts.get("succeeded", 0)
    terminal_bad = counts.get("failed", 0) + counts.get("dead", 0) + counts.get("canceled", 0)
    if succeeded >= expected:
        return True
    still_revivable = total - terminal_bad  # queued/running/succeeded sub-jobs
    if terminal_bad > 0 and still_revivable < expected:
        # No combination of the remaining (non-terminally-bad) sub-jobs
        # could ever reach `expected` successes any more.
        return False
    return None


def fan_out_terminal_status(conn: psycopg.Connection, audit_id: str, stage: str) -> str | None:
    """`"succeeded"`/`"failed"` once the fan-out group `stage` has reached a
    terminal outcome, `None` while still in progress. A caller (the
    agent_api job-completion/failure handler) calls this after each
    sub-job's own completion to decide whether to drive the *parent*
    `(audit_id, stage)` `core.audit_stages` row (and hence `on_stage_
    complete`'s join check) — never automatically, so a single sub-job's
    completion event is handled exactly once by whichever caller observes
    the group becoming terminal first (itself free of any race: `on_stage_complete`
    /`record_stage_result` are idempotent, so two callers racing to
    observe "now terminal" at once simply both call it and only one
    `UPDATE` actually changes a row).
    """
    satisfied = _fan_out_satisfied(conn, audit_id, stage)
    if satisfied is True:
        return "succeeded"
    if satisfied is False:
        return "failed"
    return None


@dataclass(frozen=True)
class JoinOutcome:
    enqueued: tuple[str, ...]
    stage_status: str


def on_stage_complete(
    conn: psycopg.Connection,
    audit_id: str,
    stage: str,
    *,
    status: str = "succeeded",
    error: dict[str, Any] | None = None,
    payload_for: Callable[[str], dict[str, Any]] | None = None,
    skip_stages: frozenset[str] = frozenset(),
) -> JoinOutcome:
    """Record `stage`'s terminal result and, if this was the completion
    that satisfies every dependency of a downstream stage, enqueue it
    exactly once (B8's own join-atomicity requirement). Intended to run
    inside the caller's transaction (`with conn.transaction():`) alongside
    the job-completion `UPDATE` itself, matching §4.6's "الإنهاء الذري"
    rule — this function only does the audit_stages write + DAG join, the
    caller does the `ops.jobs` completion around it.

    `skip_stages` (B29 Part A3): candidates this call must never enqueue a
    job for, even though their dependencies are satisfied — used only by
    `run_validate_target`'s `policy_text` (user-supplied document) branch,
    which completes `fetch_policy` itself in-process (no real scanner
    dispatch makes sense when the document text is already in hand) and
    must not race a real scan node also claiming that same stage.
    """
    changed = record_stage_result(conn, audit_id, stage, status, error=error)
    enqueued: list[str] = []
    if not changed:
        # Already terminal from a previous call with this same outcome —
        # still worth re-checking joins in case a previous attempt crashed
        # between recording the result and enqueueing downstream work, but
        # never re-applying the stage's own side effects (those are gated
        # separately by `apply_stage_once`).
        pass
    if status == "failed":
        if stage in DEAD_END_ON_FAILURE_STAGES:
            # A dead-end-on-failure stage (`tibyan.worker.dag.
            # DEAD_END_ON_FAILURE_STAGES` — `HARD_FAILURE_STAGES` plus
            # `extract_claims`, B33b) blocks every stage that (directly or
            # transitively) depends on it, so the normal downstream-join
            # loop below would never reach `finalize` —
            # `run_finalize`/`finalize_audit` is the ONLY code path that
            # ever writes `core.audits.status` or emits the real `done` SSE
            # event (`_emit_progress` above). Without this, ANY such
            # failure (not only the `claim={}` case, `doc/
            # OPEN_QUESTIONS.md#44`, and — B33b — not only the three
            # HARD_FAILURE_STAGES either: a hard `extract_claims` failure,
            # e.g. a fixture quote that doesn't verify, or every real LLM
            # provider in the fallback chain exhausted, deadlocked the
            # audit at `queued` past any real deadline) left the audit
            # frozen on `queued`/`running` forever — `finalize` was simply
            # never enqueued. Enqueueing it directly here, bypassing the
            # normal dependency check (its real dependency, `render_pdf`,
            # will never run), restores the invariant every audit —
            # success or dead-end failure — eventually reaches exactly one
            # terminal `core.audits.status` and exactly one `done` event.
            # `finalize_audit` itself still only names an overall `failed`
            # audit for `HARD_FAILURE_STAGES` (Analysis 3 §4.3's own closed
            # list, unchanged) — a failed `extract_claims` alone resolves
            # to `completed_with_limitations`, never `failed`.
            record = QUEUE.enqueue(
                conn,
                EnqueueRequest(
                    queue="pipeline",
                    stage="finalize",
                    payload={},
                    idempotency_key=f"{audit_id}:finalize",
                    audit_id=audit_id,
                ),
            )
            return JoinOutcome(
                enqueued=("finalize",) if record.created else (), stage_status=status
            )
        return JoinOutcome(enqueued=(), stage_status=status)

    for candidate in downstream_candidates(stage):
        if candidate in FAN_OUT_STAGES:
            continue  # run_sessions is only ever started by start_audit's own fan-out
        if candidate in skip_stages:
            continue
        deps = dependencies_of(candidate)
        satisfied = True
        for dep in deps:
            if dep in FAN_OUT_STAGES:
                fan = _fan_out_satisfied(conn, audit_id, dep)
                if fan is not True:
                    satisfied = False
                    break
            else:
                dep_status = stage_status(conn, audit_id, dep)
                if dep_status not in _PASSING_STATUSES:
                    satisfied = False
                    break
        if not satisfied:
            continue
        key = f"{audit_id}:{candidate}"
        queue_name = "capture" if candidate in SCANNER_STAGES else "pipeline"
        # §4.6's fixed routing rule: "capture ⟵ pool='sa'" — every
        # capture-queue job requires the Saudi-vantage pool explicitly; a
        # scan node only ever requests `pools=['sa']` for itself (never
        # `'any'`), so a capture job left at the default `pool='any'` would
        # simply never be claimed.
        pool = "sa" if queue_name == "capture" else "any"
        record = QUEUE.enqueue(
            conn,
            EnqueueRequest(
                queue=queue_name,
                stage=candidate,
                payload=(payload_for(candidate) if payload_for else {}),
                idempotency_key=key,
                audit_id=audit_id,
                pool=pool,
            ),
        )
        if record.created:
            enqueued.append(candidate)
    return JoinOutcome(enqueued=tuple(enqueued), stage_status=status)


def start_audit(conn: psycopg.Connection, audit_id: str) -> None:
    """Enqueue the one entry-point stage (`validate_target`, no deps)."""
    QUEUE.enqueue(
        conn,
        EnqueueRequest(
            queue="pipeline",
            stage="validate_target",
            payload={},
            idempotency_key=f"{audit_id}:validate_target",
            audit_id=audit_id,
        ),
    )


def enqueue_run_sessions_fan_out(
    conn: psycopg.Connection,
    audit_id: str,
    subs: tuple[str, ...],
    *,
    payload_for: Callable[[str], dict[str, Any]],
) -> None:
    """Enqueue the `run_sessions` fan-out's `len(subs)` sub-jobs.

    B30 §2: `len(subs)` is now a real per-audit parameter (live mode's
    smaller before-only fan-out vs lab's larger before+after_reject one,
    `tibyan.worker.dag.FAN_OUT_STAGES["run_sessions"]` (4) remains lab's
    own unchanged default) — `_fan_out_satisfied` derives its "expected"
    count from however many rows this call actually inserts for this one
    audit, not from a single global constant, so any non-empty `subs` here
    resolves correctly. Still refuses an empty fan-out outright: zero
    sub-jobs would leave `_fan_out_satisfied` with nothing to ever
    resolve `True` against.
    """
    if not subs:
        raise ValueError("run_sessions fan-out needs at least one sub-job, got 0")
    for sub in subs:
        QUEUE.enqueue(
            conn,
            EnqueueRequest(
                queue="capture",
                stage="run_sessions",
                pool="sa",
                payload=payload_for(sub),
                idempotency_key=f"{audit_id}:run_sessions:{sub}",
                audit_id=audit_id,
                group_key=audit_id,
            ),
        )


def finalize_audit(conn: psycopg.Connection, audit_id: str) -> str:
    """Compute and persist the final `core.audits.status`
    (`ref.audit_status`): `failed` only if a hard-failure stage
    (`validate_target`/`fetch_policy`/the whole `run_sessions` fan-out)
    failed outright; `completed_with_limitations` if anything else is
    `degraded`/`failed`; `completed` otherwise. Idempotent: calling this
    twice for the same audit re-derives and re-writes the same status
    rather than erroring, so a retried `finalize` job is harmless.
    """
    rows = conn.execute(
        "SELECT stage, status FROM core.audit_stages WHERE audit_id = %s", (audit_id,)
    ).fetchall()
    by_stage = {stage: status for stage, status in rows}

    hard_failed = any(by_stage.get(stage) == "failed" for stage in HARD_FAILURE_STAGES)
    if hard_failed:
        final_status = "failed"
    elif any(status == "degraded" for status in by_stage.values()) or any(
        status == "failed" for status in by_stage.values()
    ):
        final_status = "completed_with_limitations"
    else:
        final_status = "completed"

    previous_row = conn.execute(
        "SELECT status FROM core.audits WHERE audit_id = %s", (audit_id,)
    ).fetchone()
    previous_status = previous_row[0] if previous_row else None
    conn.execute(
        "UPDATE core.audits SET status = %s, finished_at = now() WHERE audit_id = %s",
        (final_status, audit_id),
    )
    if previous_status != final_status:
        # Only on the call that actually changes the value — a retried
        # `finalize` job re-deriving the SAME status (B8's own idempotency
        # guarantee, unchanged) must not emit a second `done` SSE event.
        _emit_progress(conn, audit_id, "done", {"outcome": final_status})
    return final_status


# B33: a hard, overall per-audit deadline, independent of any single
# stage's own queue lease. An audit still `queued`/`running` well past
# this age is not "almost done" -- the lease reaper (`tibyan.worker.
# __main__`) already recovers a single dead worker's abandoned JOB; this
# covers the case the reaper cannot (a stage stuck in a real infinite
# loop/hang while its OWN worker stays alive, e.g. a never-idle page the
# browser-capture observation window itself failed to bound, or simply
# too many audits queued at once for how fast this pool can drain them).
AUDIT_DEADLINE_SECONDS = 600.0


def sweep_stuck_audits(
    conn: psycopg.Connection, *, deadline_seconds: float = AUDIT_DEADLINE_SECONDS
) -> list[str]:
    """Finds every audit still `queued`/`running` whose `created_at` is
    older than `deadline_seconds`, marks it `failed` with a clear,
    honest Arabic error (never silently stuck, never a bare stack trace),
    and returns the list of audit ids it swept. Safe to call repeatedly
    from several worker processes at once -- `UPDATE ... WHERE status IN
    (...)` only ever matches a row still in a non-terminal status, so a
    second sweeper racing the first simply updates zero rows for an
    audit the first one already moved to `failed`.
    """
    rows = conn.execute(
        """
        UPDATE core.audits
        SET status = 'failed', finished_at = now()
        WHERE status IN ('queued', 'running')
          AND created_at < now() - (%(deadline)s * interval '1 second')
        RETURNING audit_id
        """,
        {"deadline": deadline_seconds},
    ).fetchall()
    swept_ids = [str(row[0]) for row in rows]
    for audit_id in swept_ids:
        conn.execute(
            """
            INSERT INTO core.audit_stages (audit_id, stage, status, started_at, finished_at, error)
            VALUES (%(audit_id)s, 'deadline_sweep', 'failed', now(), now(), %(error)s)
            ON CONFLICT (audit_id, stage) DO NOTHING
            """,
            {
                "audit_id": audit_id,
                "error": Json(
                    {
                        "code": "audit_deadline_exceeded",
                        "detail_ar": (
                            "تجاوز هذا الفحص المهلة القصوى المسموحة دون اكتمال، "
                            "وأُنهي تلقائياً لمنع بقائه عالقاً إلى ما لا نهاية."
                        ),
                    }
                ),
            },
        )
    return swept_ids


__all__ = [
    "STAGE_STATUSES",
    "AUDIT_DEADLINE_SECONDS",
    "JoinOutcome",
    "apply_stage_once",
    "enqueue_run_sessions_fan_out",
    "fan_out_terminal_status",
    "finalize_audit",
    "on_stage_complete",
    "record_stage_result",
    "record_stage_started",
    "stage_status",
    "start_audit",
    "sweep_stuck_audits",
]
