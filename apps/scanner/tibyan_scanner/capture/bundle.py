"""B19/B20 session 3 — real wiring: turns one real `browser_session.
run_browser_session` capture (`BrowserCapturedSession`) into the real
`CaptureBundle` wire shape `packages/schemas/src/schema/capture-bundle.
schema.json` already defines (built in B2, never produced by any real
capture path until this phase — `doc/OPEN_QUESTIONS.md#73/#75`), so it can
be uploaded for real via `tibyan_scanner.protocol.client.AgentV1Client.
complete_job`.

No Pydantic/`tibyan_schemas` dependency here (same posture as `tibyan_scanner.
protocol.models`'s own docstring: "no Pydantic dependency added to this
independent package") — this module builds a plain dict matching the
schema; the API side (which already depends on `tibyan-schemas`) is where
`tibyan_schemas.models.CaptureBundle.model_validate(...)` enforces the
shape for real.

**Disclosed correlation limitation (new, found while building this
module):** `egress_proxy.ProxiedRequestEvent` (the I8 allow/block record)
never carries a request's full URL — for an HTTPS `CONNECT` tunnel the
proxy structurally cannot see anything past `CONNECT host:port` (encrypted
bytes beyond that), per `egress_proxy`'s own docstring. BEH-04's initiator
chains (`CapturedRequestInitiator`), by contrast, are keyed by the exact
CDP-observed request URL. The two cannot be joined on a request's URL for
HTTPS traffic. This module correlates them approximately instead: each
`ProxiedRequestEvent` is matched, in first-seen order, to the next not-yet
-consumed `CapturedRequestInitiator` sharing the same `target_etld1` — exact
when a session makes at most one request per third-party eTLD+1 (true for
every lab scenario today), approximate otherwise. An event with no match
gets `initiator_chain=[]` (empty, never invented) — logged as
`doc/OPEN_QUESTIONS.md#80`, not silently assumed precise.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from tibyan_common.etld1 import etld1
from tibyan_common.signing import NodeIdentity
from tibyan_scanner.capture.browser_session import BrowserCapturedSession

AGENT_VERSION = "tibyan-scanner/0.2-b19b20s3"

# evid.sessions.banner_outcome / evid.sessions.flow — same disclosed
# simplification `tibyan.adapters.db.evidence_ingest.BANNER_OUTCOME_FOR_FLOW`
# applies server-side for the pre-existing static-fetch path: E3 (consent-UI
# automation) is not built (`doc/DECISIONS.md#D-ENG-B20-1`, assigned to
# B22), so "after_reject"/"after_accept" are navigated via a query-string
# stand-in, never a real banner click — this module never claims otherwise.
_BANNER_OUTCOME_FOR_CONSENT_STATE: dict[str, str] = {
    "before": "NO_BANNER",
    "after_reject": "BANNER_FOUND_REJECT_OK",
    "after_accept": "BANNER_FOUND_REJECT_OK",
}


def _db_flow(consent_state: str) -> str:
    if consent_state == "before":
        return "baseline"
    if "reject" in consent_state:
        return "reject"
    return "accept"


def _canonical_bytes(fields: Mapping[str, Any]) -> bytes:
    """A simple, stdlib-only canonical encoding (sorted keys, no
    whitespace, UTF-8) for this bundle's own content-integrity signature —
    deliberately NOT `tibyan.adapters.db.canonical_hash` (that module lives
    in `apps/api`, which `apps/scanner` may never import,
    `.importlinter#scanner-never-imports-api`). This is a narrower concern
    than I9's row_hash chain (which the API-side ingest writer computes
    per-row after parsing this bundle) — it only proves the bundle this
    node signed is the exact bundle that arrived, independent of transport
    -level request signing (`tibyan_common.signing.sign_request`, which
    covers the whole HTTP call, not the bundle's own semantic content).
    """
    return json.dumps(fields, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode(
        "utf-8"
    )


def build_capture_bundle(
    session: BrowserCapturedSession,
    *,
    job_id: str,
    audit_id: str,
    node_id: str,
    scan_profile_id: str,
    session_id: str,
    consent_state: str,
    repetition_no: int,
    started_at: datetime,
    identity: NodeIdentity,
) -> dict[str, Any]:
    """Build one real `CaptureBundle`-shaped dict (matching `packages/
    schemas/src/schema/capture-bundle.schema.json` field-for-field) from one
    real `BrowserCapturedSession`, signed with this node's real Ed25519
    identity. `documents`/`input_actions`/`artifacts` are real empty lists
    here, not omissions: this capture path never fetches a policy document
    (that is `fetch_policy`'s own job) and performs zero synthetic input
    actions (E3 not built, I14 trivially satisfied by there being none).
    """
    banner_outcome = (
        "BANNER_BLOCKED_BY_BOT_WALL"
        if session.bot_wall is not None and session.bot_wall.detected
        else _BANNER_OUTCOME_FOR_CONSENT_STATE.get(consent_state, "NO_BANNER")
    )

    session_dict: dict[str, Any] = {
        "session_id": session_id,
        "job_id": job_id,
        "flow": _db_flow(consent_state),
        "repetition_no": repetition_no,
        "profile_id": scan_profile_id,
        "browser_version": session.chromium_version,
        "user_agent": f"TibyanScanner/{AGENT_VERSION} (+chromium)",
        "started_at": started_at.isoformat(),
        "status": "captured",
        "banner_outcome": banner_outcome,
        # CON-08 (B27): the real, read-only structural consent-UI snapshot
        # (`tibyan_scanner.capture.consent_ui.detect_consent_ui_snapshot`)
        # this session's own capture took — `{}` only when navigation
        # failed or no banner-like element was recognised at all, never a
        # fabricated empty finding on a real banner this pass missed.
        "banner_info": (
            session.consent_ui_snapshot.to_jsonable()
            if session.consent_ui_snapshot is not None
            else {}
        ),
        "zero_window_start_ms": 0,
        "input_actions_in_zero_window": 0,
        # B33c/I14: the real observation-window timing this capture
        # actually used (`tibyan_scanner.capture.browser_session.
        # run_browser_session`'s own min/quiet/max loop) — `capped=True`
        # means the page never went network-quiet for the configured
        # period and the window ended at its maximum instead (the
        # existing closed limitation code `zero_window_capped` applies).
        "observation_window_ms": session.observation_window_ms,
        "observation_window_capped": session.observation_window_capped,
    }

    # Approximate correlation (see module docstring): a FIFO queue per
    # target eTLD+1 of BEH-04 initiator results, consumed one-for-one
    # against the I8-gated request log in observed order.
    initiators_by_etld1: dict[str, list[Any]] = defaultdict(list)
    for initiator in session.request_initiators:
        initiators_by_etld1[initiator.target_etld1].append(initiator)

    events: list[dict[str, Any]] = []
    for seq, request in enumerate(session.requests):
        queue = initiators_by_etld1.get(request.target_etld1)
        matched = queue.pop(0) if queue else None
        initiator_chain = list(matched.chain) if matched is not None else []
        events.append(
            {
                "session_id": session_id,
                "seq": seq,
                "t_ms": 0,  # disclosed: the egress proxy does not timestamp
                # individual requests relative to navigation start today.
                "consent_state": consent_state,
                "in_zero_window": False,
                "trigger_kind": "resource_load",
                "interaction_level": "none",
                "type": "REQUEST",
                "method": request.method,
                "target_host": request.target_host,
                "target_etld1": request.target_etld1,
                "query_param_names": [],
                "initiator_chain": initiator_chain,
                "payload_status": "blocked" if not request.allowed else "not_captured",
                "body_field_names": [],
                "client_blocked": not request.allowed,
                "detail": (
                    {"blocked_reason": request.blocked_reason}
                    if request.blocked_reason
                    else {}
                ),
            }
        )

    # B31 Part A (`doc/DECISIONS.md#D-ENG-B31-1`): the schema's own
    # `value_observations[].event_ref` field (`"<session_id>#<event.seq>"`,
    # `packages/schemas/src/schema/capture-bundle.schema.json`) has existed
    # since B2 but no producer ever set it until now — without it,
    # `tibyan.worker.stages.run_analyze_behavior` had no way to tell WHICH
    # request a cookie/storage observation belongs to, so `tibyan.domain.
    # event_strength.classify_event_strength` could never see a real
    # identifier attached to a real third-party REQUEST event at all
    # (evidence_level could never exceed 1 for ANY browser_v1 capture,
    # ever, regardless of cookie classification — the deeper, real root
    # cause this session traced past the cookie-capture fix alone).
    # Approximate correlation (first REQUEST event seen for the
    # observation's own eTLD+1, same disclosed-approximate style as the
    # initiator-chain correlation above) — exact when a session makes at
    # most one request per third-party eTLD+1 (true for every lab scenario
    # today), same documented limit as `initiator_chain`'s own correlation.
    first_request_seq_by_etld1: dict[str, int] = {}
    for ev in events:
        if ev["type"] != "REQUEST":
            continue
        first_request_seq_by_etld1.setdefault(ev["target_etld1"], ev["seq"])

    def _event_ref_for_domain(domain: str) -> str | None:
        if not domain:
            return None
        matched_seq = first_request_seq_by_etld1.get(etld1(domain))
        return f"{session_id}#{matched_seq}" if matched_seq is not None else None

    value_observations: list[dict[str, Any]] = []
    seq = 0
    for cookie in session.cookies:
        value_observations.append(
            {
                "session_id": session_id,
                "source_kind": "cookie_jar",
                "snapshot_label": "post_navigation",
                "seq": seq,
                "name": cookie.name,
                "scope_host": cookie.domain,
                "event_ref": _event_ref_for_domain(cookie.domain),
                "value_fingerprint": cookie.redacted.value_fp.hex(),
                "value_len": cookie.redacted.value_len,
                "entropy_bits": cookie.redacted.entropy_millibits / 1000.0,
                "charset_class": cookie.redacted.charset_class,
                # B31 Part A (`doc/DECISIONS.md#D-ENG-B31-1`): the real
                # elapsed ms (from navigation start) THIS specific snapshot
                # was taken at -- `tibyan.worker.stages.run_analyze_behavior`
                # reads it back as this observation's `t_ms` so `tibyan.
                # domain.identifiers.classify_identifiers`'s own "stable
                # within session (>=2 distinctly-timestamped observations)"
                # test (E4 §5.6(ب) step 3a) has real evidence to work with —
                # `evid.value_observations` has no dedicated `t_ms` column
                # (unlike `evid.events`), and `attrs` is already the real,
                # schema-declared free-form field for exactly this kind of
                # extra per-observation fact (`additionalProperties: true`).
                "attrs": {"t_ms": cookie.t_ms},
            }
        )
        seq += 1
    for item in session.local_storage:
        value_observations.append(
            {
                "session_id": session_id,
                "source_kind": "local_storage",
                "snapshot_label": "post_navigation",
                "seq": seq,
                "name": item.key,
                "scope_host": item.domain,
                "event_ref": _event_ref_for_domain(item.domain),
                "value_fingerprint": item.redacted.value_fp.hex(),
                "value_len": item.redacted.value_len,
                "entropy_bits": item.redacted.entropy_millibits / 1000.0,
                "charset_class": item.redacted.charset_class,
                "attrs": {"t_ms": item.t_ms},
            }
        )
        seq += 1

    content: dict[str, Any] = {
        "job_id": job_id,
        "audit_id": audit_id,
        "node_id": node_id,
        "agent_version": AGENT_VERSION,
        "chromium_version": session.chromium_version,
        "scan_profile_id": scan_profile_id,
        # B24: real discriminator (`packages/schemas/src/schema/
        # capture-bundle.schema.json#/properties/capture_kind`) read by
        # `tibyan.agent_api.stage_hooks.on_job_completed` to route this
        # bundle to the real `insert_browser_capture` writer instead of the
        # pre-existing thin lab stand-in path.
        "capture_kind": "browser_v1",
        "documents": [],
        "sessions": [session_dict],
        "events": events,
        "value_observations": value_observations,
        "input_actions": [],
        "artifacts": [],
    }

    digest = hashlib.sha256(_canonical_bytes(content)).digest()
    signature = identity.private_key.sign(digest)

    return {
        **content,
        "bundle_sha256": digest.hex(),
        "signature": signature.hex(),
        "key_id": identity.key_id,
    }


__all__ = ["AGENT_VERSION", "build_capture_bundle"]
