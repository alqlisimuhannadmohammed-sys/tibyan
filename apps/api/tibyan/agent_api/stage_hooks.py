"""What `agent_api`'s `/jobs/{id}/complete` and `/jobs/{id}/fail` handlers
do once the underlying `ops.jobs` row itself is marked done: the real
`evid.*` ingestion for the two scanner-dispatched stages
(`fetch_policy`/`run_sessions`) and the DAG-join continuation
(`tibyan.worker.pipeline.on_stage_complete`) — the exact "queue a job →
agent_api serves it → scanner claims and executes it → uploads evidence →
pipeline stages run" chain the B8 task describes, with the join point
living here because this is where a capture result first lands back in
PostgreSQL.
"""

from __future__ import annotations

import uuid
from typing import Any

import psycopg

from tibyan.adapters.db.evidence_ingest import (
    insert_browser_capture,
    insert_document,
    insert_session,
    insert_tracker_request_event,
)
from tibyan.worker.pipeline import fan_out_terminal_status, on_stage_complete


# B36 (policy-discovery gap): a bilingual, honest message for the one
# closed fail code an operator/owner is most likely to actually read —
# "the site is reachable, no policy could be found" is a meaningfully
# different situation from a DNS failure or a bot-wall block, and deserves
# its own plain-language explanation rather than a bare code string. Not a
# second fail-code vocabulary (I17): still the same closed `FAIL_CODES`
# set in `tibyan_scanner.protocol.models`, this only attaches a message.
_FAIL_CODE_DETAIL_AR: dict[str, str] = {
    "policy_not_found": (
        "لم نعثر على سياسة خصوصية قابلة للقراءة آليًا على هذا الموقع. "
        "يمكنك لصق رابطها يدويًا عند إنشاء فحص جديد."
    ),
}


def _job_row(conn: psycopg.Connection, job_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT audit_id, stage, payload FROM ops.jobs WHERE job_id = %s", (job_id,)
    ).fetchone()
    if row is None:
        return None
    audit_id, stage, payload = row
    return {
        "audit_id": str(audit_id) if audit_id is not None else None,
        "stage": stage,
        "payload": payload,
    }


def on_job_completed(
    conn: psycopg.Connection, *, job_id: str, bundle: dict[str, Any], node_id: uuid.UUID | None
) -> None:
    job = _job_row(conn, job_id)
    if job is None or job["audit_id"] is None:
        return
    audit_id, stage, payload = job["audit_id"], job["stage"], job["payload"]

    if stage == "fetch_policy":
        # B29 Part A: the scanner's real `capture.policy_fetch.
        # fetch_policy_document` result (`tibyan_scanner.__main__.
        # _run_fetch_policy`) — `lang`/`source`/`final_url`/`detail` are now
        # real values it computed (language ratio, discovery trace,
        # fetch_method), not the B8 thin-slice's hardcoded
        # `'ar'`/`'auto_discovered'`/`{}`. `.get(...)` fallbacks keep every
        # pre-existing test bundle (built before this phase, carrying none
        # of these keys) working unchanged.
        insert_document(
            conn,
            audit_id=audit_id,
            url=payload.get("target_url", ""),
            final_url=bundle.get("final_url"),
            text_original=bundle.get("text_original", ""),
            http_status=bundle.get("http_status", 200),
            lang=bundle.get("lang", "ar"),
            source=bundle.get("source", "auto_discovered"),
            extraction_method=bundle.get("fetch_method", "guarded_fetch_html"),
            detail=bundle.get("detail") or {},
        )
        on_stage_complete(conn, audit_id, "fetch_policy")
        return

    if stage == "run_sessions":
        consent_state = payload.get("consent_state", "before")
        # B24: a real browser-captured bundle (`tibyan_scanner.capture.
        # bundle.browser_capture_to_bundle`) is discriminated by
        # `capture_kind="browser_v1"` — the thin lab stand-in bundle
        # (`tibyan_scanner.capture.session.CapturedSession` via
        # `test_lab_pipeline_e2e.py`'s own `_run_scanner_agent`) carries no
        # such key and keeps using the pre-existing thin path unchanged, so
        # this is purely additive (no regression to the B8 thin-slice
        # pipeline this branch has served since that phase).
        is_browser_capture = bundle.get("capture_kind") == "browser_v1"
        # The real `CaptureBundle` wire shape (`tibyan_scanner.capture.
        # bundle.build_capture_bundle`) carries no separate top-level
        # `bot_wall` key — BEH-11's own detection already folds into the
        # one session this bundle describes via its real, closed
        # `banner_outcome` value (`BANNER_BLOCKED_BY_BOT_WALL`,
        # `packages/schemas/src/schema/taxonomy/banner-outcomes.schema.json`),
        # which is what is read here rather than inventing a second signal.
        session_payload = (bundle.get("sessions") or [{}])[0] if is_browser_capture else {}
        bot_wall_detected = session_payload.get("banner_outcome") == "BANNER_BLOCKED_BY_BOT_WALL"
        # CON-08 (B27): the real, read-only structural consent-UI snapshot
        # a `capture_kind="browser_v1"` session carries in its own
        # `banner_info` (`tibyan_scanner.capture.consent_ui`, `{}` when
        # none was captured/recognised) — the non-browser thin lab path
        # never sets this key, so `session_payload` (already `{}` for it
        # above) yields `{}` here too, unchanged behaviour.
        session_id = insert_session(
            conn,
            audit_id=audit_id,
            job_id=job_id,
            node_id=node_id,
            flow=payload.get("flow", "before"),
            repetition_no=payload.get("repetition_no", 1),
            consent_state=consent_state,
            bot_wall_detected=bot_wall_detected,
            banner_info=session_payload.get("banner_info") or {},
            # B33c/I14: the real observation-window outcome this session's
            # own capture measured (`None`/`False` for the non-browser thin
            # lab path, same "absent, never fabricated" treatment as
            # `banner_info` above).
            observation_window_ms=session_payload.get("observation_window_ms"),
            observation_window_capped=bool(session_payload.get("observation_window_capped")),
        )
        if is_browser_capture:
            # BEH-04/06/07/08/11 (B24): the real evidence-ingest writer for
            # a real captured browser session — `evid.events`/`evid.
            # value_observations` rows this audit previously had zero of
            # for any browser-driven capture (`doc/phases/
            # B19-B20-report.md`'s own disclosed gap).
            insert_browser_capture(
                conn,
                audit_id=audit_id,
                session_id=session_id,
                consent_state=consent_state,
                bundle=bundle,
            )
        elif bundle.get("matches_recipient"):
            insert_tracker_request_event(
                conn,
                audit_id=audit_id,
                session_id=session_id,
                seq=1,
                consent_state=consent_state,
                target_host=bundle.get("tracker_host", ""),
                target_etld1=bundle.get("tracker_etld1", ""),
            )
        terminal = fan_out_terminal_status(conn, audit_id, "run_sessions")
        if terminal == "succeeded":
            on_stage_complete(conn, audit_id, "run_sessions", status="succeeded")
        elif terminal == "failed":
            on_stage_complete(
                conn, audit_id, "run_sessions", status="failed",
                error={"code": "all_capture_sessions_failed"},
            )
        return


def on_job_failed(conn: psycopg.Connection, *, job_id: str, code: str) -> None:
    job = _job_row(conn, job_id)
    if job is None or job["audit_id"] is None:
        return
    audit_id, stage = job["audit_id"], job["stage"]

    if stage == "fetch_policy":
        error: dict[str, Any] = {"code": code}
        detail_ar = _FAIL_CODE_DETAIL_AR.get(code)
        if detail_ar is not None:
            error["detail_ar"] = detail_ar
        on_stage_complete(conn, audit_id, "fetch_policy", status="failed", error=error)
        return

    if stage == "run_sessions":
        terminal = fan_out_terminal_status(conn, audit_id, "run_sessions")
        if terminal == "failed":
            on_stage_complete(
                conn, audit_id, "run_sessions", status="failed",
                error={"code": "all_capture_sessions_failed", "last": code},
            )
        # else: some sub-jobs may still succeed (retried/claimed by another
        # node) — the group is not yet terminal, nothing to route.
        return


__all__ = ["on_job_completed", "on_job_failed"]
