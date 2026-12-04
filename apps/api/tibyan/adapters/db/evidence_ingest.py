"""The real `evid.*` ingestion adapter used by `agent_api`'s job-completion
handler (Analysis/Detailed Analysis 3.txt §4.5.7: "`tibyan_worker`...
`INSERT` على `evid.*` عبر خدمة الإدخال فقط"). This *is* that ingest
service, for the one capture-evidence shape B8's thin pipeline slice needs
(`evid.documents`, `evid.sessions`, `evid.events`) — row_hash computed with
`tibyan.adapters.db.canonical_hash.row_hash` (B3) from the semantic
columns, never a random placeholder, so a real `evid.seal_evidence()` /
`evid.verify_chain()` round-trip against these rows is genuine, not a
staged success.

**Disclosed scope** (consistent with every prior phase's own disclosure
discipline): this module does not implement `evid.value_observations`/
`evid.input_actions`/`evid.artifacts` ingestion — B8's lab integration test
only needs documents/sessions/events to prove the full
queue→agent_api→real-capture→seal_evidence→gate chain. A fuller ingest
service (the full `apps/api/tibyan/ingest/` layer Analysis 3 §4.4 describes)
remains open work, tracked in `doc/OPEN_QUESTIONS.md`.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import psycopg
from psycopg.types.json import Json

from tibyan.adapters.db.canonical_hash import row_hash

# evid.sessions.banner_outcome CHECK (0003_evid.sql) — only the two outcomes
# this module's caller (the run_sessions capture-flow reducer) can ever
# produce for a lab scenario with cmp_style=SIMPLE_ACCEPT_REJECT are used.
BANNER_OUTCOME_FOR_FLOW: dict[str, str] = {
    "before": "NO_BANNER",
    "after_reject": "BANNER_FOUND_REJECT_OK",
    "after_accept": "BANNER_FOUND_REJECT_OK",
}


def insert_document(
    conn: psycopg.Connection,
    *,
    audit_id: str,
    url: str,
    text_original: str,
    fetched_at: datetime | None = None,
    http_status: int = 200,
    lang: str = "ar",
    final_url: str | None = None,
    source: str = "auto_discovered",
    extraction_method: str = "guarded_fetch_html",
    detail: dict[str, Any] | None = None,
) -> uuid.UUID:
    """`source`/`extraction_method`/`detail` (B29 Part A): real, caller-
    supplied values rather than the B8 thin-slice's hardcoded
    `'auto_discovered'`/`'guarded_fetch_html'`/`{}` — every pre-existing
    caller that passes none of them keeps exactly that old behaviour
    (default arguments unchanged). `source` must be one of `evid.documents`'
    own closed CHECK list (`'auto_discovered'|'user_url'|'user_text'|
    'lens'`) — never `'user_supplied'` (not a member; that tag belongs in
    `detail` only, per A3's own literal wording).
    """
    document_id = uuid.uuid4()
    fetched = fetched_at or datetime.now(UTC)
    resolved_final_url = final_url if final_url is not None else url
    resolved_detail = detail if detail is not None else {}
    fields = {
        "audit_id": audit_id,
        "kind": "privacy_policy",
        "source": source,
        "url": url,
        "final_url": resolved_final_url,
        "fetched_at": fetched.isoformat(),
        "http_status": http_status,
        "lang": lang,
        "extraction_method": extraction_method,
        "text_original": text_original,
        "detail": resolved_detail,
    }
    h = row_hash("evid.documents", fields)
    conn.execute(
        """
        INSERT INTO evid.documents
          (document_id, audit_id, kind, source, url, final_url, fetched_at, http_status,
           lang, extraction_method, text_original, sha256_text, detail, row_hash)
        VALUES (%(document_id)s, %(audit_id)s, %(kind)s, %(source)s, %(url)s, %(final_url)s,
                %(fetched_at)s, %(http_status)s, %(lang)s, %(extraction_method)s,
                %(text_original)s, sha256(convert_to(%(text_original)s, 'UTF8')),
                %(detail)s, %(row_hash)s)
        """,
        {
            "document_id": document_id,
            "audit_id": audit_id,
            "kind": fields["kind"],
            "source": fields["source"],
            "url": url,
            "final_url": resolved_final_url,
            "fetched_at": fetched,
            "http_status": http_status,
            "lang": lang,
            "extraction_method": fields["extraction_method"],
            "text_original": text_original,
            "detail": Json(resolved_detail),
            "row_hash": h,
        },
    )
    return document_id


def insert_session(
    conn: psycopg.Connection,
    *,
    audit_id: str,
    job_id: str,
    node_id: uuid.UUID | None,
    flow: str,
    repetition_no: int,
    consent_state: str,
    started_at: datetime | None = None,
    bot_wall_detected: bool = False,
    banner_info: dict[str, Any] | None = None,
    observation_window_ms: int | None = None,
    observation_window_capped: bool = False,
) -> uuid.UUID:
    session_id = uuid.uuid4()
    started = started_at or datetime.now(UTC)
    # CON-08 (B27): the real, read-only structural consent-UI snapshot a
    # `capture_kind="browser_v1"` bundle's own `sessions[0].banner_info`
    # carries (`tibyan_scanner.capture.consent_ui.detect_consent_ui_
    # snapshot`, `{}` when none was captured/recognised) — this column has
    # existed since B2/B3 with every caller writing a hardcoded `{}` until
    # this phase; a semantic value now entering it belongs in this row's
    # own `row_hash` (`doc/spec/canonical-hash.md`: "fields must contain
    # only the semantic columns"), not left out of it.
    banner_info_value = banner_info or {}
    # evid.sessions.flow CHECK only allows baseline/reject/accept/partial —
    # the richer consent_state (before/after_reject/...) is tracked on the
    # events this session owns, not on the session row itself.
    db_flow = "baseline" if flow == "before" else ("reject" if "reject" in flow else "accept")
    # BEH-11 (B24): a real bot-wall detection on this session's own
    # navigation overrides the flow-derived guess — literal
    # `banner_outcome='BANNER_BLOCKED_BY_BOT_WALL'`
    # (`tibyan_scanner.capture.bot_wall.BANNER_OUTCOME_BOT_WALL`), checked
    # before the flow mapping below since a challenge page pre-empts
    # whatever banner the flow would otherwise imply.
    banner_outcome = (
        "BANNER_BLOCKED_BY_BOT_WALL"
        if bot_wall_detected
        else BANNER_OUTCOME_FOR_FLOW.get(consent_state, "NO_BANNER")
    )
    fields = {
        "audit_id": audit_id,
        "job_id": job_id,
        "flow": db_flow,
        "repetition_no": repetition_no,
        "profile_id": "sa_visitor_v1",
        "browser_version": "lab-http-capture/1",
        "user_agent": "TibyanScanner/0.1 (+lab)",
        "started_at": started.isoformat(),
        "status": "captured",
        "banner_outcome": banner_outcome,
        "banner_info": banner_info_value,
        # B33c/I14: the real observation-window outcome a
        # `capture_kind="browser_v1"` session reports (`None`/`False` for
        # the pre-existing thin lab path, which never ran a real browser
        # observation window at all — honest absence, never a fabricated
        # value).
        "observation_window_ms": observation_window_ms,
        "observation_window_capped": observation_window_capped,
    }
    h = row_hash("evid.sessions", fields)
    conn.execute(
        """
        INSERT INTO evid.sessions
          (session_id, audit_id, job_id, node_id, flow, repetition_no, profile_id,
           browser_version, user_agent, started_at, ended_at, status, banner_outcome,
           banner_info, observation_window_ms, observation_window_capped, row_hash)
        VALUES (%(session_id)s, %(audit_id)s, %(job_id)s, %(node_id)s, %(flow)s,
                %(repetition_no)s, %(profile_id)s, %(browser_version)s, %(user_agent)s,
                %(started_at)s, %(ended_at)s, 'captured', %(banner_outcome)s, %(banner_info)s,
                %(observation_window_ms)s, %(observation_window_capped)s, %(row_hash)s)
        """,
        {
            "session_id": session_id,
            "audit_id": audit_id,
            "job_id": job_id,
            "node_id": node_id,
            "flow": db_flow,
            "repetition_no": repetition_no,
            "profile_id": fields["profile_id"],
            "browser_version": fields["browser_version"],
            "user_agent": fields["user_agent"],
            "started_at": started,
            "ended_at": started,
            "banner_outcome": banner_outcome,
            "banner_info": Json(banner_info_value),
            "observation_window_ms": observation_window_ms,
            "observation_window_capped": observation_window_capped,
            "row_hash": h,
        },
    )
    return session_id


def insert_tracker_request_event(
    conn: psycopg.Connection,
    *,
    audit_id: str,
    session_id: uuid.UUID,
    seq: int,
    consent_state: str,
    target_host: str,
    target_etld1: str,
    t_ms: int = 0,
) -> int:
    """One `REQUEST`/`PIXEL` event for an observed real HTTP request to a
    third-party host during capture — only inserted when the real capture
    actually saw one (never a placeholder "nothing happened" row).
    """
    fields: dict[str, Any] = {
        "audit_id": audit_id,
        "seq": seq,
        "t_ms": t_ms,
        "consent_state": consent_state,
        "in_zero_window": False,
        "trigger_kind": "resource_load",
        "interaction_level": "none",
        "type": "PIXEL",
        "target_host": target_host,
        "target_etld1": target_etld1,
        "payload_status": "readable",
    }
    h = row_hash("evid.events", fields)
    row = conn.execute(
        """
        INSERT INTO evid.events
          (audit_id, session_id, seq, t_ms, consent_state, in_zero_window, trigger_kind,
           interaction_level, type, target_host, target_etld1, payload_status, row_hash)
        VALUES (%(audit_id)s, %(session_id)s, %(seq)s, %(t_ms)s, %(consent_state)s,
                %(in_zero_window)s, %(trigger_kind)s, %(interaction_level)s, %(type)s,
                %(target_host)s, %(target_etld1)s, %(payload_status)s, %(row_hash)s)
        RETURNING event_id
        """,
        {
            "audit_id": audit_id,
            "session_id": session_id,
            "seq": seq,
            "t_ms": t_ms,
            "consent_state": consent_state,
            "in_zero_window": False,
            "trigger_kind": fields["trigger_kind"],
            "interaction_level": fields["interaction_level"],
            "type": fields["type"],
            "target_host": target_host,
            "target_etld1": target_etld1,
            "payload_status": fields["payload_status"],
            "row_hash": h,
        },
    ).fetchone()
    assert row is not None
    event_id: int = row[0]
    return event_id


@dataclass(frozen=True)
class BrowserCaptureInsertResult:
    """What `insert_browser_capture` actually wrote — handed to the worker
    so a later stage (`tibyan.worker.stages.run_analyze_behavior`, BEH-06/
    07/08) can re-read exactly these rows without a second full-audit scan
    being the only way to discover what changed this call.
    """

    event_ids: tuple[int, ...]
    vo_ids: tuple[int, ...]


def insert_browser_capture(
    conn: psycopg.Connection,
    *,
    audit_id: str,
    session_id: uuid.UUID,
    consent_state: str,
    bundle: dict[str, Any],
) -> BrowserCaptureInsertResult:
    """The real `evid.events`/`evid.value_observations` writer for a
    `capture_kind="browser_v1"` bundle (`tibyan_scanner.capture.bundle.
    browser_capture_to_bundle`'s real output) — the ingest half this
    project's own `doc/phases/B19-B20-report.md` named as the explicit,
    disclosed gap ("لا evid.value_observations/evid.events كاتب موجود...
    للالتقاطات المتصفحية بعد"). Same discipline as every other `evid.*`
    writer in this module: `row_hash` computed from the real semantic
    columns via `tibyan.adapters.db.canonical_hash.row_hash` (never a
    placeholder), one real `INSERT` per real observed row (never a
    synthetic "nothing happened" row), real append-only hash-chain
    triggers (`evid.append_ledger`, `apps/api/migrations/sql/
    0004_functions_triggers.sql`) fire exactly as they do for every other
    `evid.*` table — this function performs no triggerless/raw-SQL
    bypass of any kind.

    `seq` is assigned here (1-based, per table, per session) rather than
    trusted from the bundle, since `UNIQUE(session_id, seq)` is the real
    constraint on both tables and a scanner-assigned `seq` could collide
    with a concurrently-ingested bundle for the same session in theory —
    in practice one session is ingested by exactly one `/complete` call,
    but assigning `seq` server-side costs nothing and removes that
    class of bug entirely.
    """
    event_ids: list[int] = []
    for i, ev in enumerate(bundle.get("events", []), start=1):
        fields: dict[str, Any] = {
            "audit_id": audit_id,
            "session_id": str(session_id),
            "seq": i,
            "t_ms": ev.get("t_ms", 0),
            "consent_state": ev.get("consent_state", consent_state),
            "in_zero_window": bool(ev.get("in_zero_window", False)),
            "trigger_kind": ev.get("trigger_kind", "resource_load"),
            "interaction_level": ev.get("interaction_level", "none"),
            "type": ev.get("type", "REQUEST"),
            "target_host": ev["target_host"],
            "target_etld1": ev["target_etld1"],
            "payload_status": ev.get("payload_status", "readable"),
            "client_blocked": bool(ev.get("client_blocked", False)),
            "initiator_chain": ev.get("initiator_chain", []),
            "detail": ev.get("detail", {}),
        }
        h = row_hash("evid.events", fields)
        row = conn.execute(
            """
            INSERT INTO evid.events
              (audit_id, session_id, seq, t_ms, consent_state, in_zero_window, trigger_kind,
               interaction_level, type, method, target_host, target_etld1, query_param_names,
               initiator_chain, payload_status, body_field_names, client_blocked, detail, row_hash)
            VALUES (%(audit_id)s, %(session_id)s, %(seq)s, %(t_ms)s, %(consent_state)s,
                    %(in_zero_window)s, %(trigger_kind)s, %(interaction_level)s, %(type)s,
                    %(method)s, %(target_host)s, %(target_etld1)s, %(query_param_names)s,
                    %(initiator_chain)s, %(payload_status)s, %(body_field_names)s,
                    %(client_blocked)s, %(detail)s, %(row_hash)s)
            RETURNING event_id
            """,
            {
                **fields,
                "method": ev.get("method"),
                "query_param_names": ev.get("query_param_names", []),
                "initiator_chain": Json(ev.get("initiator_chain", [])),
                "body_field_names": ev.get("body_field_names", []),
                "detail": Json(ev.get("detail", {})),
                "row_hash": h,
            },
        ).fetchone()
        assert row is not None
        event_ids.append(row[0])

    vo_ids: list[int] = []
    for i, vo in enumerate(bundle.get("value_observations", []), start=1):
        # Unit conversion documented on both ends — see
        # `tibyan_scanner.capture.bundle`'s own module docstring
        # (`_MILLIBITS_PER_BIT`) for why this is a real, disclosed,
        # intentionally lossless-for-realistic-magnitudes round trip.
        entropy_millibits = round(float(vo["entropy_bits"]) * 1000)
        value_fp = bytes.fromhex(vo["value_fingerprint"])
        # B31 Part A (`doc/DECISIONS.md#D-ENG-B31-1`): resolve the bundle's
        # own `event_ref` ("<session_id>#<bundle event seq>") to the real
        # `evid.events.event_id` this call just inserted above — the
        # bundle's 0-based `seq` for event index `k` is this loop's own
        # `event_ids[k]` (events are inserted, in order, immediately above,
        # one DB id per bundle index), so no second lookup/query is needed.
        # `None` (no ref, or a ref this bundle's own events don't cover) is
        # kept honestly as `NULL`, never guessed.
        event_id_for_vo: int | None = None
        event_ref = vo.get("event_ref")
        if event_ref:
            _ref_session, _sep, ref_seq_s = str(event_ref).rpartition("#")
            if ref_seq_s.isdigit():
                ref_seq = int(ref_seq_s)
                if 0 <= ref_seq < len(event_ids):
                    event_id_for_vo = event_ids[ref_seq]
        fields = {
            "audit_id": audit_id,
            "session_id": str(session_id),
            "seq": i,
            "source_kind": vo["source_kind"],
            "name": vo["name"],
            "value_fp": value_fp,
            "value_len": vo["value_len"],
            "entropy_millibits": entropy_millibits,
            "charset_class": vo["charset_class"],
        }
        h = row_hash("evid.value_observations", fields)
        row = conn.execute(
            """
            INSERT INTO evid.value_observations
              (audit_id, session_id, source_kind, event_id, seq, name, scope_host,
               value_fp, value_len, entropy_millibits, charset_class, attrs, row_hash)
            VALUES (%(audit_id)s, %(session_id)s, %(source_kind)s, %(event_id)s, %(seq)s,
                    %(name)s, %(scope_host)s, %(value_fp)s, %(value_len)s,
                    %(entropy_millibits)s, %(charset_class)s, %(attrs)s, %(row_hash)s)
            RETURNING vo_id
            """,
            {
                **fields,
                "event_id": event_id_for_vo,
                "scope_host": vo.get("scope_host"),
                "attrs": Json(vo.get("attrs", {})),
                "row_hash": h,
            },
        ).fetchone()
        assert row is not None
        vo_ids.append(row[0])

    return BrowserCaptureInsertResult(event_ids=tuple(event_ids), vo_ids=tuple(vo_ids))


__all__ = [
    "BANNER_OUTCOME_FOR_FLOW",
    "BrowserCaptureInsertResult",
    "insert_browser_capture",
    "insert_document",
    "insert_session",
    "insert_tracker_request_event",
]
