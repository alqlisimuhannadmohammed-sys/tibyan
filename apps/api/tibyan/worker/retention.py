"""SEC-05's real I/O: read `ops.retention_policies` + `evid.artifacts`/
`evid.artifact_lifecycle`, call the pure `tibyan.domain.retention.
artifacts_due_for_purge`, and write the result back as real
`evid.artifact_lifecycle(action='body_deleted')` rows plus one `ops.audit_
log` row per purge (OPS-04 — every SEC-05 action is itself an OPS-04
audit-log entry, not a parallel, untracked side channel).

**Not wired into the `pipeline`/`capture`/`render` queues deliberately.**
Analysis 3 §4.5's own evidence-lifecycle row calls this a `maintenance`
job, but the `maintenance` queue name that already exists in `ops.jobs`
(`0005_ops.sql`) is, as of B8, only ever used as `tibyan.worker.pipeline.
apply_stage_once`'s idempotency-marker queue — there is still no real
job-consuming `maintenance` worker loop anywhere in this codebase (a
separate, pre-existing gap, not opened or closed by this phase). Building
one is out of SEC-05's own scope. Instead this module exposes one plain,
directly-callable function — `run_purge_expired_artifacts` — the same
shape as `ops.purge_audit()`'s own SQL function (`0004_functions_
triggers.sql`): a real, auditable action a runbook/cron entry invokes
directly (`tools/run_retention_purge.py`), not a job silently polled off a
queue. `doc/DECISIONS.md#D-ENG-B23-*` records this as an explicit,
disclosed scope line, not an oversight.

Runs with **zero real purges today** against the actual pipeline — not a
bug: `ops.retention_policies` has zero seeded rows (no TTL value decided
yet, see `tibyan.domain.retention`'s own docstring) AND `evid.artifacts`
itself has no writer anywhere in the application yet (`doc/OPEN_
QUESTIONS.md`) — so the two real queries below always see zero candidate
rows on the real pipeline, independently of either gap being closed.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import psycopg

from tibyan.adapters.db.audit_log import write_audit_log
from tibyan.domain.retention import (
    ArtifactRecord,
    RetentionPolicy,
    artifacts_due_for_purge,
)


def _load_policies(conn: psycopg.Connection) -> list[RetentionPolicy]:
    rows = conn.execute("SELECT kind, ttl_days FROM ops.retention_policies").fetchall()
    return [RetentionPolicy(kind=kind, ttl_days=ttl_days) for kind, ttl_days in rows]


def _load_candidate_artifacts(conn: psycopg.Connection) -> list[ArtifactRecord]:
    """One row per `evid.artifacts` row, already joined (by the query, not
    by this function re-deriving it) against:
    - its earliest `action='created'` lifecycle timestamp (`created_at`,
      `NULL` if none was ever recorded — `evid.artifacts` itself carries no
      timestamp column, "state changes here, never on artifacts itself").
    - whether a `body_deleted` lifecycle row already exists for it.
    """
    rows = conn.execute(
        """
        SELECT
            a.artifact_id,
            a.kind,
            (SELECT min(l.at) FROM evid.artifact_lifecycle l
             WHERE l.artifact_id = a.artifact_id AND l.action = 'created') AS created_at,
            EXISTS (
                SELECT 1 FROM evid.artifact_lifecycle l
                WHERE l.artifact_id = a.artifact_id AND l.action = 'body_deleted'
            ) AS already_purged
        FROM evid.artifacts a
        ORDER BY a.artifact_id
        """
    ).fetchall()
    return [
        ArtifactRecord(
            artifact_id=str(artifact_id),
            kind=kind,
            created_at=created_at,
            already_purged=bool(already_purged),
        )
        for artifact_id, kind, created_at, already_purged in rows
    ]


def run_purge_expired_artifacts(
    conn: psycopg.Connection, *, actor: str = "system:retention"
) -> list[dict[str, Any]]:
    """Real, idempotent purge pass. Returns the list of artifacts purged
    *by this call* (an artifact already purged by an earlier call is simply
    absent from `_load_candidate_artifacts`'s "not already_purged" facts
    the next time, by construction — never re-logged).
    """
    now: datetime = conn.execute("SELECT now()").fetchone()[0]  # type: ignore[index]
    policies = _load_policies(conn)
    artifacts = _load_candidate_artifacts(conn)
    decisions = artifacts_due_for_purge(artifacts, policies, now=now)

    purged: list[dict[str, Any]] = []
    for decision in decisions:
        with conn.transaction():
            conn.execute(
                "INSERT INTO evid.artifact_lifecycle (artifact_id, action, reason, actor) "
                "VALUES (%s, %s, %s, %s)",
                (
                    decision.artifact_id,
                    decision.action,
                    f"ops.retention_policies: kind={decision.policy_kind} "
                    f"ttl_days={decision.ttl_days}",
                    actor,
                ),
            )
            write_audit_log(
                conn,
                actor=actor,
                action="artifact_body_deleted",
                subject=decision.artifact_id,
                detail={
                    "policy_kind": decision.policy_kind,
                    "ttl_days": decision.ttl_days,
                    "age_days": round(decision.age_days, 3),
                },
            )
        purged.append(
            {
                "artifact_id": decision.artifact_id,
                "policy_kind": decision.policy_kind,
                "ttl_days": decision.ttl_days,
                "age_days": decision.age_days,
            }
        )
    return purged


__all__ = ["run_purge_expired_artifacts"]
