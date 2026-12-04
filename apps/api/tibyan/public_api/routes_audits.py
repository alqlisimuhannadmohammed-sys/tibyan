"""The audit lifecycle routes — Analysis 3 §4.7.2's REST table, R1 column,
plus C16/C19 (cancel, `stages[]`). Every DB write here either is the exact
`tibyan.worker.{orchestrator,pipeline}` entry point B8 already built
(`create_lab_audit`/`start_audit`) or a plain `core.*` read — this router
never reimplements pipeline/gate logic, only kicks it off and reads its
real, already-committed results back out.
"""

from __future__ import annotations

import json
import os
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

import psycopg
from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import Response, StreamingResponse
from psycopg.errors import UniqueViolation
from psycopg.types.json import Json

from tibyan.adapters.db.audit_log import write_audit_log
from tibyan.adapters.queue.postgres_queue import listen, wait_for_notification
from tibyan.domain.gate_checklist import GateFactsForChecklist, build_gate_checklist
from tibyan.domain.regulatory import TopicMapFact, match_topic_ids
from tibyan.public_api.bundle import build_bundle_zip
from tibyan.public_api.deps import (
    CurrentUser,
    check_queue_not_full,
    check_rate_limit,
    current_user_optional,
    get_conn,
    open_targets_enabled,
    rate_limit_key,
)
from tibyan.public_api.errors import (
    PROBLEM_JSON_RESPONSES,
    AuthenticationRequiredError,
    AuthorizationRequiredError,
    LabModeDisabledError,
    NotFoundError,
    RecentAuditExistsError,
    TargetBlockedError,
    ValidationFailedError,
)
from tibyan.public_api.graph import fetch_graph
from tibyan.public_api.labels import labels_for_codes, verdict_kind_label
from tibyan.public_api.pagination import clamp_limit, decode_cursor, encode_cursor
from tibyan.public_api.schemas import (
    AuditCreatedResponse,
    AuditLinks,
    AuditListItem,
    AuditListPage,
    AuditStatusResponse,
    CancelResponse,
    ClaimOut,
    ClaimsPage,
    ConsentMatrixCellOut,
    ConsentMatrixOut,
    ConsentMatrixRowOut,
    ConsentPersistenceOut,
    CoverageOut,
    CoverageRowOut,
    CreateAuditLabRequest,
    CreateAuditRequest,
    EvidenceEntityOut,
    EvidenceItemOut,
    GateConditionOut,
    GraphOut,
    HumanReviewOut,
    LabeledCode,
    ObservationOut,
    ObservationsOut,
    RegulatoryRefOut,
    RegulatoryRelevanceOut,
    ReportAppendixOut,
    ReportCoverageBucketOut,
    ReportExternalPartyOut,
    ReportFindingOut,
    ReportGlobalLimitsOut,
    ReportHeaderOut,
    ReportInsufficientRowOut,
    ReportLabeledCodeOut,
    ReportOut,
    ReportQuoteOut,
    ReportScopeOut,
    ReportSummaryOut,
    ReportVerdictCountOut,
    ReportVerdictOut,
    ReportViewOut,
    ReportWhatWeObservedOut,
    StageInfo,
    VerdictDetailOut,
    VerdictsPage,
    VerdictSummaryOut,
)
from tibyan.worker.orchestrator import TAXONOMY_VERSION, create_lab_audit
from tibyan.worker.pipeline import start_audit
from tibyan_common.etld1 import etld1 as etld1_of_host
from tibyan_common.url_tracking_params import strip_tracking_params

router = APIRouter(prefix="/api/v1", tags=["audits"], responses=PROBLEM_JSON_RESPONSES)

# "Recent" window for `recent_audit_exists` (409) — Analysis 3 §4.7.2 names
# the code but never a number (doc/PLAN.md: numeric thresholds are phase-10
# calibration work). Placeholder, pending owner review.
RECENT_AUDIT_WINDOW_SECONDS = int(os.environ.get("TIBYAN_RECENT_AUDIT_WINDOW_SECONDS", "600"))


def _links(audit_id: str) -> AuditLinks:
    base = f"/api/v1/audits/{audit_id}"
    # `AuditLinks.self_`'s alias is the literal string "self" — constructing
    # with a `self=...` keyword would collide with `BaseModel.__init__`'s
    # own bound `self` parameter, so this goes through `model_validate`
    # (a plain dict, no keyword-argument binding) instead.
    return AuditLinks.model_validate(
        {
            "self": base, "stream": f"{base}/stream", "report": f"{base}/report",
            "coverage": f"{base}/coverage", "consent_matrix": f"{base}/consent-matrix",
            "graph": f"{base}/graph", "bundle": f"{base}/bundle",
            "observations": f"{base}/observations",
            "report_pdf": f"{base}/report/pdf",
        }
    )


def _lab_mode_enabled() -> bool:
    return os.environ.get("TIBYAN_LAB_MODE_ENABLED") == "1"


def _target_etld1_for_url(url: str) -> str:
    host = urlsplit(url).hostname or url
    return etld1_of_host(host)


def _require_authorization_accepted(accepted: bool) -> None:
    if not accepted:
        raise AuthorizationRequiredError()


def _verdict_label(verdict: str) -> dict[str, str]:
    """`label_ar`/`label_en` for a `ref.verdict_kind` code — Analysis 6
    §7.8.1's own named "unknown code" fallback (the raw code itself) if a
    taxonomy version this server does not recognize is ever encountered,
    never a silently invented label.
    """
    return verdict_kind_label(verdict) or {"label_ar": verdict, "label_en": verdict}


def _existing_idempotent_response(
    conn: psycopg.Connection, key: str
) -> AuditCreatedResponse | None:
    row = conn.execute(
        "SELECT a.audit_id, a.status, a.vantage_pool FROM ops.idempotency_keys k "
        "JOIN core.audits a ON a.audit_id = k.audit_id WHERE k.key = %s",
        (key,),
    ).fetchone()
    if row is None:
        return None
    audit_id, status, vantage_pool = row
    return AuditCreatedResponse(
        audit_id=str(audit_id),
        status=status,
        vantage_pool=vantage_pool,
        links=_links(str(audit_id)),
    )


@router.post("/audits", response_model=AuditCreatedResponse, status_code=202)
def create_audit(
    body: CreateAuditRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser | None = Depends(current_user_optional),
) -> AuditCreatedResponse:
    if not idempotency_key.strip():
        raise ValidationFailedError(
            errors=[{"field": "Idempotency-Key", "reason": "must not be blank"}]
        )

    existing = _existing_idempotent_response(conn, idempotency_key)
    if existing is not None:
        return existing

    check_rate_limit(conn, key=rate_limit_key(request, user))
    check_queue_not_full(conn)
    _require_authorization_accepted(body.authorization.accepted)

    # B30 §2: the live-mode lock that used to reject every `mode='live'`
    # request outright (before B29's real E1 claim extraction existed) is
    # removed. A live `scan_profile` carries no `"claim"` key at all
    # (`{profile_id, site_url, policy_url, policy_text, lens_submission_id}`,
    # built below) — `tibyan.worker.stages.run_validate_target` already
    # reads that exact shape as "use the real E1 extraction path", not an
    # error (`doc/OPEN_QUESTIONS.md#44`/B29 Part A4). Lab mode is unaffected
    # (still its own branch below, unchanged).
    owner_id = user.user_id if user is not None else None
    actor = _audit_log_actor(user)

    if isinstance(body, CreateAuditLabRequest):
        if not _lab_mode_enabled():
            raise LabModeDisabledError()
        with conn.transaction():
            audit_id = create_lab_audit(
                conn,
                etld1=body.etld1,
                site_url=body.site_url,
                policy_url=body.policy_url,
                policy_text=body.policy_text,
                claim=body.claim,
            )
            if owner_id is not None:
                conn.execute(
                    "UPDATE core.audits SET owner_id = %s WHERE audit_id = %s", (owner_id, audit_id)
                )
            audit_id = _store_idempotency_key_or_get_existing(conn, idempotency_key, audit_id)
            write_audit_log(
                conn,
                actor=actor,
                action="audit_created",
                subject=audit_id,
                detail={"mode": "lab", "etld1": body.etld1},
            )
        return AuditCreatedResponse(
            audit_id=audit_id, status="queued", vantage_pool="sa", links=_links(audit_id)
        )

    target_etld1 = _target_etld1_for_url(body.url)
    # VERDICT-POWER-3 item 3: display/idempotency only -- utm_*/fbclid/gclid/
    # mc_cid/mc_eid/ref_src stripped so two submissions of the same real page
    # that only differ by tracking params collapse to the same stored target
    # and the same displayed URL. The real fetch target (`site_url` below)
    # keeps the literal URL the user submitted, untouched.
    normalized_url = strip_tracking_params(body.url)
    # B35 (OWNER DECISION, doc/DECISIONS.md): open-target mode replaces
    # this allowlist check with the scanner's own mandatory, always-on
    # SSRF/authorization checks (tibyan_scanner.ssrf.resolve_and_pin,
    # authorization.require) -- those never become optional regardless of
    # this flag, and run unconditionally on every real connection whether
    # or not the target was pre-authorized here. Strict mode (this flag
    # unset/0) is unchanged: tools/authorize_domain.py keeps working
    # exactly as before.
    if not open_targets_enabled():
        authorized = conn.execute(
            "SELECT 1 FROM core.authorized_domains "
            "WHERE etld1 = %s AND (expires_at IS NULL OR expires_at > now())",
            (target_etld1,),
        ).fetchone()
        if authorized is None:
            raise TargetBlockedError()

    recent = conn.execute(
        """
        SELECT a.audit_id FROM core.audits a JOIN core.targets t ON t.target_id = a.target_id
        WHERE t.etld1 = %s AND a.status IN ('queued', 'running')
          AND a.created_at > now() - (%s * interval '1 second')
        ORDER BY a.created_at DESC LIMIT 1
        """,
        (target_etld1, RECENT_AUDIT_WINDOW_SECONDS),
    ).fetchone()
    if recent is not None:
        raise RecentAuditExistsError(links={"existing": f"/api/v1/audits/{recent[0]}"})

    with conn.transaction():
        target_row = conn.execute(
            "SELECT target_id FROM core.targets WHERE normalized_origin = %s", (normalized_url,)
        ).fetchone()
        if target_row is None:
            target_id = str(uuid.uuid4())
            conn.execute(
                "INSERT INTO core.targets (target_id, normalized_origin, etld1) "
                "VALUES (%s, %s, %s)",
                (target_id, normalized_url, target_etld1),
            )
        else:
            target_id = str(target_row[0])

        audit_id = str(uuid.uuid4())
        conn.execute(
            """
            INSERT INTO core.audits
              (audit_id, target_id, owner_id, source, mode, authorization_ack, scan_profile,
               allow_fallback_vantage, taxonomy_version, ruleset_version, prompt_set_version)
            VALUES (%s, %s, %s, %s, 'live', %s, %s, %s, %s, 'b9-thin-slice', 'b9-thin-slice')
            """,
            (
                audit_id,
                target_id,
                owner_id,
                body.source,
                Json(
                    {
                        "text_version": body.authorization.ack_version,
                        # B35: a real finding fixed while implementing
                        # open-target mode -- this was the literal string
                        # "now", never an actual timestamp, so no audit's
                        # acknowledgment was ever really time-stamped.
                        "accepted_at": datetime.now(UTC).isoformat(),
                        "requester_hash": "anonymous" if user is None else user.user_id,
                    }
                ),
                Json(
                    {
                        "profile_id": body.scan_profile,
                        # B30 §2: `site_url` is what `run_validate_target`'s
                        # `sub_payload` (`tibyan.worker.stages`) reads to
                        # build every real `run_sessions` job's
                        # `target_url` — without it a live audit's fan-out
                        # would crash on a missing dict key the moment it
                        # ran, deep inside the pipeline instead of here.
                        "site_url": body.url,
                        "policy_url": body.documents.policy_url,
                        "policy_text": body.documents.policy_text,
                        # C18 (Analysis 6 §8.6.1): a display-only hint, never
                        # read by any gate/evidence-coverage query (I11).
                        "lens_submission_id": body.lens_submission_id,
                    }
                ),
                body.allow_fallback_vantage,
                TAXONOMY_VERSION,
            ),
        )
        start_audit(conn, audit_id)
        audit_id = _store_idempotency_key_or_get_existing(conn, idempotency_key, audit_id)
        write_audit_log(
            conn,
            actor=actor,
            action="audit_created",
            subject=audit_id,
            detail={"mode": "live", "etld1": target_etld1},
        )

    return AuditCreatedResponse(
        audit_id=audit_id, status="queued", vantage_pool="sa", links=_links(audit_id)
    )


def _audit_log_actor(user: CurrentUser | None) -> str:
    """OPS-04: the honest actor identity for whichever code path already
    has (or doesn't have) a `CurrentUser` — never invents an identity this
    request doesn't actually have.
    """
    return "anonymous" if user is None else f"user:{user.user_id}"


def _store_idempotency_key_or_get_existing(
    conn: psycopg.Connection, key: str, audit_id: str
) -> str:
    """Insert the `(key -> audit_id)` mapping, or — if a concurrent request
    with the SAME key won the race — return that winner's `audit_id`
    instead, so two racing identical requests always converge on one audit,
    never two (the real property an `Idempotency-Key` header exists to
    guarantee).
    """
    try:
        conn.execute(
            "INSERT INTO ops.idempotency_keys (key, audit_id) VALUES (%s, %s)", (key, audit_id)
        )
        return audit_id
    except UniqueViolation:
        row = conn.execute(
            "SELECT audit_id FROM ops.idempotency_keys WHERE key = %s", (key,)
        ).fetchone()
        assert row is not None
        return str(row[0])


def _fetch_audit_row(conn: psycopg.Connection, audit_id: str) -> tuple[Any, ...]:
    row = conn.execute(
        """
        SELECT a.audit_id, a.status, a.mode, a.source, a.vantage_pool,
               a.created_at, a.started_at, a.finished_at, t.etld1
        FROM core.audits a JOIN core.targets t ON t.target_id = a.target_id
        WHERE a.audit_id = %s
        """,
        (audit_id,),
    ).fetchone()
    if row is None:
        raise NotFoundError()
    return row


_NAMED_IMPACT: dict[tuple[str, str], str] = {
    # B32b: render_pdf is a real Arabic renderer now (`tibyan_renderer.
    # render`) -- this degraded case means a real render attempt actually
    # FAILED for this specific audit (caught, never crashed the pipeline;
    # `tibyan.worker.stages.run_render_pdf`'s own `except` branch), not
    # "the renderer doesn't exist yet" (the old, now-stale B8 wording).
    ("render_pdf", "degraded"): "تعذّر إنتاج ملف PDF فعلياً لهذه المراجعة.",
    # B33: tibyan.worker.pipeline.sweep_stuck_audits's own real terminal
    # state for an audit that exceeded AUDIT_DEADLINE_SECONDS without
    # completing -- never a silent hang, always this explicit Arabic
    # message surfaced through the same real stage-list mechanism.
    ("deadline_sweep", "failed"): (
        "تجاوز هذا الفحص المهلة القصوى المسموحة دون اكتمال، وأُنهي تلقائياً."
    ),
}


# B36: `fetch_policy`'s own closed `failure_code` values already distinguish
# these three real situations (see `tibyan_scanner.__main__.
# _map_exception_to_fail_code` / `tibyan_scanner.capture.policy_fetch`) --
# this is a pure read-side mapping, never a second vocabulary a scanner
# could independently drift from (I17).
_FETCH_POLICY_CAUSE: dict[str, str] = {
    "dns_failure": "dns_failure",
    "target_forbidden": "blocked",
    "policy_not_found": "no_link",
}


@router.get("/audits/{audit_id}", response_model=AuditStatusResponse)
def get_audit(audit_id: str, conn: psycopg.Connection = Depends(get_conn)) -> AuditStatusResponse:
    row = _fetch_audit_row(conn, audit_id)
    _, status, mode, source, vantage_pool, created_at, started_at, finished_at, _ = row

    stage_rows = conn.execute(
        "SELECT stage, status, error, started_at, finished_at FROM core.audit_stages "
        "WHERE audit_id = %s ORDER BY started_at NULLS LAST, stage",
        (audit_id,),
    ).fetchall()
    def _stage_info(
        stage: str, stage_status: str, error: dict[str, Any] | None, s_started: Any, s_finished: Any
    ) -> StageInfo:
        failure_code = (error or {}).get("code") if error else None
        cause = _FETCH_POLICY_CAUSE.get(failure_code) if stage == "fetch_policy" and failure_code else None
        detail_ar = (error or {}).get("detail_ar") if error else None
        return StageInfo(
            stage=stage,
            status=stage_status,
            failure_code=failure_code,
            cause=cause,
            detail_ar=detail_ar,
            named_impact=_NAMED_IMPACT.get((stage, stage_status)),
            started_at=s_started,
            finished_at=s_finished,
        )

    stages = [_stage_info(*row) for row in stage_rows]

    verdict_rows = conn.execute(
        "SELECT verdict, count(*) FROM core.verdicts WHERE audit_id = %s GROUP BY verdict",
        (audit_id,),
    ).fetchall()
    verdict_counts = {str(v): n for v, n in verdict_rows}

    # B33: a real, honest count of other real rows -- only meaningful
    # while THIS audit is itself still queued (ahead of it = created
    # earlier, still queued).
    queue_position = None
    if status == "queued":
        pos_row = conn.execute(
            "SELECT count(*) FROM core.audits "
            "WHERE status = 'queued' AND created_at < %s",
            (created_at,),
        ).fetchone()
        queue_position = pos_row[0] if pos_row else 0

    return AuditStatusResponse(
        audit_id=str(audit_id),
        status=status,
        mode=mode,
        source=source,
        vantage_pool=vantage_pool,
        stages=stages,
        verdict_counts=verdict_counts,
        created_at=created_at,
        started_at=started_at,
        finished_at=finished_at,
        links=_links(str(audit_id)),
        queue_position=queue_position,
    )


@router.get("/audits", response_model=AuditListPage)
def list_audits(
    cursor: str | None = None,
    limit: int | None = None,
    conn: psycopg.Connection = Depends(get_conn),
    user: CurrentUser | None = Depends(current_user_optional),
) -> AuditListPage:
    """Scoped to the authenticated user (placeholder bearer-token scheme,
    `doc/ASSUMPTIONS.md`) — there is no "list all audits" endpoint in
    Analysis 3 §4.7.2 at all, by design (R1 is anonymous/capability-URL
    based, so there is no server-side notion of "mine" without this
    phase's own additive auth layer). Anonymous callers get
    `authentication_required` (401), not an empty/global list.
    """
    if user is None:
        raise AuthenticationRequiredError()
    page_size = clamp_limit(limit)
    params: list[Any] = [user.user_id]
    where = "a.owner_id = %s"
    if cursor:
        created_at, last_id = decode_cursor(cursor)
        where += " AND (a.created_at, a.audit_id) < (%s, %s)"
        params.extend([created_at, last_id])
    rows = conn.execute(
        f"""
        SELECT a.audit_id, a.status, a.mode, t.etld1, a.created_at
        FROM core.audits a JOIN core.targets t ON t.target_id = a.target_id
        WHERE {where}
        ORDER BY a.created_at DESC, a.audit_id DESC
        LIMIT %s
        """,
        (*params, page_size + 1),
    ).fetchall()
    has_more = len(rows) > page_size
    rows = rows[:page_size]
    items = [
        AuditListItem(
            audit_id=str(audit_id),
            status=status,
            mode=mode,
            target_etld1=target_etld1,
            created_at=created_at,
            links=_links(str(audit_id)),
        )
        for audit_id, status, mode, target_etld1, created_at in rows
    ]
    next_cursor = (
        encode_cursor((rows[-1][4].isoformat(), str(rows[-1][0]))) if has_more and rows else None
    )
    return AuditListPage(items=items, next_cursor=next_cursor)


@router.get("/audits/{audit_id}/claims", response_model=ClaimsPage)
def list_claims(
    audit_id: str,
    cursor: str | None = None,
    limit: int | None = None,
    conn: psycopg.Connection = Depends(get_conn),
) -> ClaimsPage:
    _fetch_audit_row(conn, audit_id)
    page_size = clamp_limit(limit)
    params: list[Any] = [audit_id]
    where = "audit_id = %s"
    if cursor:
        document_id, seq = decode_cursor(cursor)
        where += " AND (document_id, seq) > (%s, %s)"
        params.extend([document_id, seq])
    rows = conn.execute(
        f"""
        SELECT claim_id, document_id, seq, quote_text, span_start, span_end,
               verifiability, condition_type, language, claim_type, polarity, modality,
               actions, data_categories, vagueness_flags
        FROM core.claims WHERE {where} ORDER BY document_id, seq LIMIT %s
        """,
        (*params, page_size + 1),
    ).fetchall()
    has_more = len(rows) > page_size
    rows = rows[:page_size]
    items = []
    for row in rows:
        (
            claim_id, document_id, seq, quote_text, span_start, span_end,
            verifiability, condition_type, language, claim_type, polarity, modality,
            actions, data_categories, vagueness_flags,
        ) = row
        items.append(
            ClaimOut(
                claim_id=str(claim_id),
                seq=seq,
                quote={
                    "text_original": quote_text,
                    "document_id": str(document_id),
                    "span": [span_start, span_end],
                },
                verifiability=verifiability,
                condition=condition_type,
                language=language,
                claim_type=claim_type,
                polarity=polarity,
                modality=modality,
                actions=list(actions),
                data_categories=list(data_categories),
                # POL-08 (B17): the claim's own lexical vagueness flags,
                # labeled the same way unmet_conditions/limitations already
                # are (Analysis 3 §4.7.1's "العناوين تأتي من الخادم كأكواد").
                vagueness_flags=[
                    LabeledCode(**c)
                    for c in labels_for_codes("vagueness", list(vagueness_flags or ()))
                ],
            )
        )
    next_cursor = (
        encode_cursor((str(rows[-1][1]), rows[-1][2])) if has_more and rows else None
    )
    return ClaimsPage(items=items, next_cursor=next_cursor)


@router.get("/audits/{audit_id}/verdicts", response_model=VerdictsPage)
def list_verdicts(
    audit_id: str,
    cursor: str | None = None,
    limit: int | None = None,
    conn: psycopg.Connection = Depends(get_conn),
) -> VerdictsPage:
    _fetch_audit_row(conn, audit_id)
    page_size = clamp_limit(limit)
    params: list[Any] = [audit_id]
    where = "audit_id = %s"
    if cursor:
        created_at, last_id = decode_cursor(cursor)
        where += " AND (created_at, verdict_id) > (%s, %s)"
        params.extend([created_at, last_id])
    rows = conn.execute(
        f"""
        SELECT verdict_id, verdict, ceiling, direction, claim_id, created_at
        FROM core.verdicts WHERE {where} ORDER BY created_at, verdict_id LIMIT %s
        """,
        (*params, page_size + 1),
    ).fetchall()
    has_more = len(rows) > page_size
    rows = rows[:page_size]
    items = []
    for verdict_id, verdict, ceiling, direction, claim_id, created_at in rows:
        label = _verdict_label(str(verdict))
        items.append(
            VerdictSummaryOut(
                verdict_id=str(verdict_id),
                verdict=str(verdict),
                label_ar=label["label_ar"],
                label_en=label["label_en"],
                ceiling=str(ceiling),
                direction=direction,
                claim_id=str(claim_id) if claim_id else None,
                created_at=created_at,
            )
        )
    next_cursor = (
        encode_cursor((rows[-1][5].isoformat(), str(rows[-1][0]))) if has_more and rows else None
    )
    return VerdictsPage(items=items, next_cursor=next_cursor)


@router.get("/audits/{audit_id}/verdicts/{verdict_id}", response_model=VerdictDetailOut)
def get_verdict(
    audit_id: str, verdict_id: str, conn: psycopg.Connection = Depends(get_conn)
) -> VerdictDetailOut:
    _fetch_audit_row(conn, audit_id)
    row = conn.execute(
        """
        SELECT verdict_id, verdict, ceiling, direction, claim_id, unmet_conditions, limitations,
               ambiguity_basis
        FROM core.verdicts WHERE audit_id = %s AND verdict_id = %s
        """,
        (audit_id, verdict_id),
    ).fetchone()
    if row is None:
        raise NotFoundError()
    (
        v_id, verdict, ceiling, direction, claim_id,
        unmet_conditions, limitations, ambiguity_basis,
    ) = row
    label = _verdict_label(str(verdict))

    claim: dict[str, Any] | None = None
    condition_type: str | None = None
    if claim_id is not None:
        claim_row = conn.execute(
            "SELECT quote_text, document_id, span_start, span_end, verifiability, condition_type, "
            "vagueness_flags FROM core.claims WHERE claim_id = %s",
            (claim_id,),
        ).fetchone()
        if claim_row is not None:
            (
                quote_text, document_id, span_start, span_end,
                verifiability, condition_type, vagueness_flags,
            ) = claim_row
            claim = {
                "quote": {
                    "text_original": quote_text,
                    "document_id": str(document_id),
                    "span": [span_start, span_end],
                },
                "verifiability": verifiability,
                "condition": condition_type,
                # POL-08 (B17): same labeled vagueness flags as `/claims`,
                # so the verdict detail view can explain an
                # `ambiguous_disclosure` verdict's own quote, not just the
                # gate-level `ambiguity_basis`.
                "vagueness_flags": [
                    LabeledCode(**c).model_dump()
                    for c in labels_for_codes("vagueness", list(vagueness_flags or ()))
                ],
            }

    evidence_rows = conn.execute(
        """
        SELECT e.event_id, s.flow, e.consent_state, ea.evidence_level, e.initiator_chain,
               ve.role, ae.confidence, ae.snapshot ->> 'name'
        FROM core.verdict_evidence ve
        JOIN evid.events e ON e.event_id = ve.event_id
        JOIN evid.sessions s ON s.session_id = e.session_id
        LEFT JOIN core.event_analysis ea ON ea.event_id = e.event_id
        LEFT JOIN core.audit_entities ae ON ae.audit_entity_id = ea.audit_entity_id
        WHERE ve.verdict_id = %s ORDER BY e.event_id
        """,
        (verdict_id,),
    ).fetchall()
    evidence = []
    for ev_row in evidence_rows:
        (
            event_id, flow, consent_state, evidence_level,
            initiator_chain, role, confidence, entity_name,
        ) = ev_row
        evidence.append(
            EvidenceItemOut(
                event_id=event_id,
                session_flow=flow,
                consent_state=str(consent_state) if consent_state else None,
                entity=EvidenceEntityOut(
                    name=entity_name, confidence=str(confidence) if confidence else None
                ),
                evidence_level=evidence_level,
                initiator_chain=list(initiator_chain) if initiator_chain else [],
                role=role,
            )
        )

    review_row = conn.execute(
        "SELECT state, reason_code, comment FROM core.human_reviews "
        "WHERE verdict_id = %s ORDER BY created_at DESC LIMIT 1",
        (verdict_id,),
    ).fetchone()
    human_review = (
        HumanReviewOut(state=review_row[0], reason_code=review_row[1], comment=review_row[2])
        if review_row
        else HumanReviewOut()
    )

    # REG-01/02/03 (B16): `reg_rows` is the frozen, verdict-time snapshot
    # (`core.verdict_legal_refs`, written once by
    # `_compute_and_insert_regulatory_relevance` and never re-read live —
    # see that function's own docstring). A topic can be matched by
    # `ref.topic_map` (REG-02) without ever having a row here, because
    # `core.verdict_legal_refs.legal_ref_id` is `NOT NULL`: a topic with no
    # documented reference literally cannot have a snapshot row. Such
    # topics are computed live below, from `condition_type`, so Analysis 6
    # §7.7.9's required empty-state phrase ("لا مرجع منظّم موثّق بعد لهذا
    # الموضوع في قاعدتنا") still has a topic to attach to in the response —
    # the web layer renders that phrase whenever `refs == []`.
    reg_rows = conn.execute(
        """
        SELECT vlr.topic_id, lr.law_name, lr.article_ref, vlr.excerpt_snapshot, lr.source_url,
               lr.verified_at, lt.label_ar
        FROM core.verdict_legal_refs vlr
        JOIN ref.legal_refs lr ON lr.legal_ref_id = vlr.legal_ref_id
        JOIN ref.legal_topics lt ON lt.topic_id = vlr.topic_id
        WHERE vlr.verdict_id = %s
        """,
        (verdict_id,),
    ).fetchall()
    by_topic: dict[str, list[RegulatoryRefOut]] = {}
    topic_label_by_id: dict[str, str | None] = {}
    for topic_id, law_name, article_ref, excerpt, source_url, verified_at, label_ar in reg_rows:
        topic_label_by_id[topic_id] = label_ar
        by_topic.setdefault(topic_id, []).append(
            RegulatoryRefOut(
                law_name=law_name, article_ref=article_ref, excerpt=excerpt,
                source_url=source_url, verified_at=str(verified_at),
            )
        )

    if condition_type is not None:
        topic_map_rows = conn.execute(
            "SELECT pattern_kind, pattern_code, topic_id FROM ref.topic_map"
        ).fetchall()
        topic_map = [TopicMapFact(kind, code, topic) for kind, code, topic in topic_map_rows]
        matched_topic_ids = match_topic_ids(condition_type, topic_map)
        unresolved_topic_ids = [t for t in matched_topic_ids if t not in by_topic]
        if unresolved_topic_ids:
            label_rows = conn.execute(
                "SELECT topic_id, label_ar FROM ref.legal_topics WHERE topic_id = ANY(%s)",
                (unresolved_topic_ids,),
            ).fetchall()
            for topic_id, label_ar in label_rows:
                by_topic.setdefault(topic_id, [])
                topic_label_by_id[topic_id] = label_ar

    regulatory_relevance = [
        RegulatoryRelevanceOut(topic=t, topic_label_ar=topic_label_by_id.get(t), refs=refs)
        for t, refs in sorted(by_topic.items())
    ]

    return VerdictDetailOut(
        verdict_id=str(v_id),
        verdict=str(verdict),
        label_ar=label["label_ar"],
        label_en=label["label_en"],
        ceiling=str(ceiling),
        direction=direction,
        claim=claim,
        evidence=evidence,
        unmet_conditions=[
            LabeledCode(**c) for c in labels_for_codes("unmet_condition", list(unmet_conditions))
        ],
        limitations=[LabeledCode(**c) for c in labels_for_codes("limitation", list(limitations))],
        # POL-08/POL-09 (B17): `core.verdicts.ambiguity_basis` existed since
        # B4/B9's own CHECK constraint (non-empty whenever verdict =
        # 'ambiguous_disclosure') but was never selected/returned here —
        # the API gave no reason at all for an `ambiguous_disclosure`
        # verdict until this phase.
        ambiguity_basis=[
            LabeledCode(**c)
            for c in labels_for_codes("ambiguity_basis", list(ambiguity_basis or ()))
        ],
        human_review=human_review,
        regulatory_relevance=regulatory_relevance,
    )


@router.get("/audits/{audit_id}/report", response_model=ReportOut)
def get_report(audit_id: str, conn: psycopg.Connection = Depends(get_conn)) -> ReportOut:
    """B12b `#42`: `AuditLinks.report` (`_links`, above) used to point here
    with no route behind it at all (a real 404 — `doc/OPEN_QUESTIONS.md#42`,
    found by B12's audit). This is the minimal, honest fix: it serves the
    real `core.reports` row `run_build_report` already inserts (`tibyan.
    worker.stages`) plus the same real `core.verdicts` summaries
    `list_verdicts` already serves — not a new report-composition engine.
    `NotFoundError` (404) if `build_report` has not run for this audit yet
    (still `queued`/`running`, or a hard-failed audit that never reached
    it) — distinct from "audit does not exist" (also 404, but checked
    first via `_fetch_audit_row`), both honest 404s, never a fabricated
    empty report.
    """
    _fetch_audit_row(conn, audit_id)
    report_row = conn.execute(
        """
        SELECT format, sha256, template_version, created_at
        FROM core.reports WHERE audit_id = %s ORDER BY created_at DESC LIMIT 1
        """,
        (audit_id,),
    ).fetchone()
    if report_row is None:
        raise NotFoundError()
    fmt, sha256, template_version, created_at = report_row

    verdict_rows = conn.execute(
        """
        SELECT verdict_id, verdict, ceiling, direction, claim_id, created_at,
               g_relation, g_quote_method, g_required_level, g_max_evidence_level,
               g_entity_confidence, g_condition_satisfied, g_exceptions_ruled_out,
               g_runs_reproduced, g_purpose_bound, g_purpose_attribution, g_verifiability,
               g_disclosure_expected, g_cover_status, limitations
        FROM core.verdicts WHERE audit_id = %s ORDER BY created_at, verdict_id
        """,
        (audit_id,),
    ).fetchall()
    verdicts = []
    for (
        verdict_id, verdict, ceiling, direction, claim_id, v_created_at,
        g_relation, g_quote_method, g_required_level, g_max_evidence_level,
        g_entity_confidence, g_condition_satisfied, g_exceptions_ruled_out,
        g_runs_reproduced, g_purpose_bound, g_purpose_attribution, g_verifiability,
        g_disclosure_expected, g_cover_status, limitations,
    ) in verdict_rows:
        label = _verdict_label(str(verdict))
        # C17: gate_checklist[]/caveats[] — real, server-computed from the
        # SAME g_* facts the DB's own i1_direct/potential_gate/
        # consistent_gate/missing_gate CHECK constraints already enforce
        # (tibyan.domain.gate_checklist), never a second judgment.
        checklist = build_gate_checklist(
            GateFactsForChecklist(
                direction=direction,
                relation=g_relation,
                quote_method=g_quote_method,
                required_level=g_required_level,
                max_evidence_level=g_max_evidence_level,
                entity_confidence=g_entity_confidence,
                condition_satisfied=g_condition_satisfied,
                exceptions_ruled_out=g_exceptions_ruled_out,
                runs_reproduced=g_runs_reproduced,
                purpose_bound=g_purpose_bound,
                purpose_attribution=g_purpose_attribution,
                verifiability=g_verifiability,
                disclosure_expected=g_disclosure_expected,
                cover_status=g_cover_status,
            )
        )
        verdicts.append(
            ReportVerdictOut(
                verdict_id=str(verdict_id),
                verdict=str(verdict),
                label_ar=label["label_ar"],
                label_en=label["label_en"],
                ceiling=str(ceiling),
                direction=direction,
                claim_id=str(claim_id) if claim_id else None,
                created_at=v_created_at,
                gate_checklist=[GateConditionOut(**row.__dict__) for row in checklist],
                caveats=[
                    LabeledCode(**c) for c in labels_for_codes("limitation", list(limitations))
                ],
            )
        )

    return ReportOut(
        audit_id=audit_id,
        format=fmt,
        template_version=template_version,
        sha256_hex=bytes(sha256).hex(),
        created_at=created_at,
        verdicts=verdicts,
    )


@router.get("/audits/{audit_id}/coverage", response_model=CoverageOut)
def get_coverage(audit_id: str, conn: psycopg.Connection = Depends(get_conn)) -> CoverageOut:
    """`GET /audits/{id}/coverage` (Analysis 3 §4.7.2's REST table, R2
    column; EVD-07, Analysis 5 §6.12) — B13. Serves the real `core.coverage`
    rows `tibyan.worker.stages._compute_and_insert_coverage` writes during
    the `build_graph` stage (B3 built the table itself with zero writer
    until this phase, `doc/OPEN_QUESTIONS.md#43`). `NotFoundError` (404) if
    `build_graph` has not run yet for this audit (still `queued`/`running`,
    or a hard-failed audit that never reached it) — an empty `rows: []` is
    never returned in place of a real 404, and a real `0/0` row (§6.12.4's
    "لا ينطبق" case) is never confused with "coverage was never computed".
    """
    _fetch_audit_row(conn, audit_id)
    coverage_rows = conn.execute(
        """
        SELECT metric, scope, verif_class, num, den, detail, ruleset_version
        FROM core.coverage WHERE audit_id = %s
        ORDER BY metric, scope, COALESCE(verif_class, '-')
        """,
        (audit_id,),
    ).fetchall()
    if not coverage_rows:
        raise NotFoundError()
    ruleset_version = coverage_rows[0][6]
    return CoverageOut(
        audit_id=audit_id,
        ruleset_version=ruleset_version,
        rows=[
            CoverageRowOut(
                metric=metric, scope=scope, verif_class=verif_class,
                num=num, den=den, detail=detail,
            )
            for metric, scope, verif_class, num, den, detail, _ruleset_version in coverage_rows
        ],
    )


@router.get("/audits/{audit_id}/observations", response_model=ObservationsOut)
def get_observations(
    audit_id: str, conn: psycopg.Connection = Depends(get_conn)
) -> ObservationsOut:
    """`GET /audits/{id}/observations` — Stage 1 quick-fix #7 (D9/AC-7.5
    "سجل الخروج الصامت" + Analysis 2 §3.13's wider `ObservationType`
    catalog, `doc/OPEN_QUESTIONS.md#43`). Serves the real `core.observations`
    rows (B2/B3 schema, zero writer anywhere in the codebase as of this
    phase) for one audit — a pure read, never a 404-gated "not computed yet"
    endpoint like `/coverage`: `core.observations` has no upstream pipeline
    stage that populates it today, so an audit with zero rows here gets a
    real, honest `rows: []`, not a 404 (there is nothing to have "not run
    yet" — the table is simply unwritten-to across the whole codebase
    today, which this endpoint reports truthfully rather than hides).

    I18: read-only display only. This query never joins `core.observations`
    to `core.verdicts`/`core.matches`, and nothing here feeds `/coverage` —
    matching the table's own schema comment ("I18: لا FK من هنا لـ
    verdicts/matches، ولا العكس").
    """
    _fetch_audit_row(conn, audit_id)
    rows = conn.execute(
        """
        SELECT observation_id, type, payload, limitations, created_at
        FROM core.observations WHERE audit_id = %s
        ORDER BY created_at, observation_id
        """,
        (audit_id,),
    ).fetchall()
    return ObservationsOut(
        audit_id=audit_id,
        rows=[
            ObservationOut(
                observation_id=str(observation_id),
                type=obs_type,
                payload=payload,
                limitations=list(limitations),
                created_at=created_at.isoformat(),
            )
            for observation_id, obs_type, payload, limitations, created_at in rows
        ],
    )


@router.get("/audits/{audit_id}/consent-matrix", response_model=ConsentMatrixOut)
def get_consent_matrix(
    audit_id: str, conn: psycopg.Connection = Depends(get_conn)
) -> ConsentMatrixOut:
    """`GET /audits/{id}/consent-matrix` (CON-04/CON-06, R2-SCOPE.md#B22) —
    serves the real `core.consent_matrix_cells`/`core.
    consent_persistence_checks` rows `tibyan.worker.stages.
    _compute_and_insert_consent_matrix` writes during the `build_graph`
    stage (both tables built this phase with zero writer until now, same
    pattern as `/coverage`'s own B13 history). `404` if `build_graph` has
    not run yet for this audit — an empty `rows: []` is never returned in
    place of a real 404 (same discipline as `get_coverage`).
    """
    _fetch_audit_row(conn, audit_id)
    cell_rows = conn.execute(
        """
        SELECT row_key, consent_state, cell_state, observed_sessions, valid_sessions,
               invalid_reasons, ruleset_version
        FROM core.consent_matrix_cells WHERE audit_id = %s
        ORDER BY row_key, consent_state
        """,
        (audit_id,),
    ).fetchall()
    if not cell_rows:
        raise NotFoundError()
    ruleset_version = cell_rows[0][6]

    rows_by_key: dict[str, list[ConsentMatrixCellOut]] = {}
    for row in cell_rows:
        (
            row_key, consent_state, cell_state, observed_sessions, valid_sessions,
            invalid_reasons, _ruleset_version,
        ) = row
        rows_by_key.setdefault(row_key, []).append(
            ConsentMatrixCellOut(
                consent_state=consent_state,
                cell_state=cell_state,
                observed_sessions=observed_sessions,
                valid_sessions=valid_sessions,
                invalid_reasons=list(invalid_reasons),
            )
        )

    persistence_rows = conn.execute(
        """
        SELECT row_key, outcome, reason FROM core.consent_persistence_checks
        WHERE audit_id = %s ORDER BY row_key
        """,
        (audit_id,),
    ).fetchall()

    return ConsentMatrixOut(
        audit_id=audit_id,
        ruleset_version=ruleset_version,
        rows=[
            ConsentMatrixRowOut(row_key=row_key, cells=cells)
            for row_key, cells in rows_by_key.items()
        ],
        persistence_checks=[
            ConsentPersistenceOut(row_key=row_key, outcome=outcome, reason=reason)
            for row_key, outcome, reason in persistence_rows
        ],
    )


@router.get("/audits/{audit_id}/graph", response_model=GraphOut)
def get_graph(audit_id: str, conn: psycopg.Connection = Depends(get_conn)) -> GraphOut:
    """`GET /audits/{id}/graph` (EVD-02, R2-SCOPE.md#B14) — serves the real
    `core.graph_nodes`/`core.graph_edges` rows `tibyan.worker.stages.
    run_build_graph` writes (`tibyan.domain.graph.build_graph`). `404` if
    `build_graph` has not run yet for this audit (see `tibyan.public_api.
    graph.fetch_graph`'s own docstring for why that is checked via
    `core.audit_stages`, not an empty-nodes heuristic).
    """
    _fetch_audit_row(conn, audit_id)
    return fetch_graph(conn, audit_id)


@router.get("/audits/{audit_id}/bundle")
def get_bundle(audit_id: str, conn: psycopg.Connection = Depends(get_conn)) -> Response:
    """`GET /audits/{id}/bundle` (EVD-05/06, R2-SCOPE.md#B14) — a
    downloadable ZIP packaging this audit's real claims/verdicts/coverage/
    graph/manifest (`tibyan.public_api.bundle.build_bundle_zip`). `404`
    (via the manifest read inside `build_bundle_zip`) if `finalize` has
    not run yet for this audit — a read-only export of already-sealed
    rows, never a new mutation path (I7/I9).
    """
    _fetch_audit_row(conn, audit_id)
    zip_bytes = build_bundle_zip(conn, audit_id)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="tibyan-bundle-{audit_id}.zip"'},
    )


@router.get("/audits/{audit_id}/report-view", response_model=ReportViewOut)
def get_report_view(audit_id: str, conn: psycopg.Connection = Depends(get_conn)) -> ReportViewOut:
    """REPORT-REWRITE: the exact same structured report content the PDF
    renders (`tibyan.public_api.report_view.build_report_view`) — `apps/
    web`'s `ResultPage` fetches this directly instead of recomputing its
    own grouping/outcome-state logic, so the on-screen report and the
    downloaded PDF can never drift apart. `404` until `build_report`/
    `gate` have produced real `core.verdicts` rows for this audit (same
    "no report row yet" honesty as `GET .../report`).
    """
    _fetch_audit_row(conn, audit_id)
    report_row = conn.execute(
        "SELECT sha256, template_version, created_at FROM core.reports "
        "WHERE audit_id = %s ORDER BY created_at DESC LIMIT 1",
        (audit_id,),
    ).fetchone()
    if report_row is None:
        raise NotFoundError()
    sha256, template_version, created_at = report_row

    from tibyan.public_api.report_view import build_report_view

    view = build_report_view(
        conn, audit_id,
        template_version=str(template_version), sha256_hex=bytes(sha256).hex(),
        created_at=created_at,
    )
    return ReportViewOut(
        header=ReportHeaderOut(**view.header.__dict__),
        summary=ReportSummaryOut(
            outcome=view.summary.outcome,
            outcome_text_ar=view.summary.outcome_text_ar,
            guidance_ar=view.summary.guidance_ar,
            claims_analyzed=view.summary.claims_analyzed,
            claims_breakdown_ar=view.summary.claims_breakdown_ar,
            coverage_sentence_ar=view.summary.coverage_sentence_ar,
            coverage_buckets=[
                ReportCoverageBucketOut(**b.__dict__) for b in view.summary.coverage_buckets
            ],
            verdict_counts=[ReportVerdictCountOut(**r.__dict__) for r in view.summary.verdict_counts],
        ),
        findings=[
            ReportFindingOut(
                verdict_id=f.verdict_id, kind=f.kind, label_ar=f.label_ar,
                quote=ReportQuoteOut(**f.quote.__dict__) if f.quote else None,
                observed_ar=f.observed_ar, meaning_ar=f.meaning_ar, confidence_ar=f.confidence_ar,
                finding_limitations=[ReportLabeledCodeOut(**c.__dict__) for c in f.finding_limitations],
            )
            for f in view.findings
        ],
        insufficient=[
            ReportInsufficientRowOut(
                topic_ar=r.topic_ar, quote=ReportQuoteOut(**r.quote.__dict__), reason_ar=r.reason_ar,
            )
            for r in view.insufficient
        ],
        global_limits=ReportGlobalLimitsOut(
            sentences_ar=list(view.global_limits.sentences_ar),
            codes=[ReportLabeledCodeOut(**c.__dict__) for c in view.global_limits.codes],
        ),
        appendix=ReportAppendixOut(
            audit_id=view.appendix.audit_id, mode=view.appendix.mode,
            template_version=view.appendix.template_version, sha256_hex=view.appendix.sha256_hex,
            created_at_ar=view.appendix.created_at_ar,
            codes_glossary=[ReportLabeledCodeOut(**c.__dict__) for c in view.appendix.codes_glossary],
            terms_glossary=[list(t) for t in view.appendix.terms_glossary],
            methodology_ar=view.appendix.methodology_ar,
        ),
        is_demo_sample=view.is_demo_sample,
        scope=(
            None if view.scope is None else ReportScopeOut(**view.scope.__dict__)
        ),
        what_we_observed=(
            None if view.what_we_observed is None else ReportWhatWeObservedOut(
                parties=[ReportExternalPartyOut(**p.__dict__) for p in view.what_we_observed.parties],
                cookie_count=view.what_we_observed.cookie_count,
                local_storage_count=view.what_we_observed.local_storage_count,
            )
        ),
        action_guidance=list(view.action_guidance),
    )


@router.get("/audits/{audit_id}/report/pdf")
def get_report_pdf(audit_id: str, conn: psycopg.Connection = Depends(get_conn)) -> Response:
    """B32b: the real PDF download. `404` (honest, never a fabricated
    empty PDF) until `render_pdf` has written a real `core.reports`
    `format='pdf'` row for this audit.

    The PDF BODY is not stored anywhere (`core.reports.storage_key` is the
    `regenerate://...` placeholder `tibyan.worker.stages.run_render_pdf`
    writes, not a real object-storage key) -- `core.reports.sha256` is a
    hash of the underlying DATA (`_pdf_content_sha256`), not of the PDF
    bytes, so this endpoint can regenerate a PDF on demand from
    `build_pdf_render_input` (the SAME real rows `run_render_pdf` already
    read once) plus this stored row's own `created_at`, and the result
    shows this exact stored `sha256` as its own manifest text even though
    the regenerated bytes are not guaranteed byte-identical to the
    original (`fpdf2`'s own internal object ordering is not byte-stable
    across repeated calls) -- "the evidence hash in the PDF matches the
    stored one" is about that visible text, not the file's own bytes.
    """
    _fetch_audit_row(conn, audit_id)
    report_row = conn.execute(
        """
        SELECT sha256, template_version, created_at FROM core.reports
        WHERE audit_id = %s AND format = 'pdf' ORDER BY created_at DESC LIMIT 1
        """,
        (audit_id,),
    ).fetchone()
    if report_row is None:
        raise NotFoundError()
    sha256, template_version, created_at = report_row

    from tibyan.worker.stages import build_report_render_view
    from tibyan_renderer.render import render_report_pdf

    render_view = build_report_render_view(
        conn, audit_id,
        template_version=str(template_version), sha256_hex=bytes(sha256).hex(),
        created_at=created_at,
    )
    rendered = render_report_pdf(view=render_view)
    return Response(
        content=rendered.body,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="tibyan-report-{audit_id}.pdf"'},
    )


@router.post("/audits/{audit_id}/cancel", response_model=CancelResponse)
def cancel_audit(audit_id: str, conn: psycopg.Connection = Depends(get_conn)) -> CancelResponse:
    """C16 (Analysis 6 §9.1): "`canceled` موجودة بلا مسار لإحداثها". Only a
    still-in-flight audit (`queued`/`running`) actually transitions;
    canceling an already-terminal audit is a disclosed no-op (its real,
    final status is returned unchanged) — the closed error list has no code
    for "already finished", so this phase treats it as idempotent rather
    than inventing an unspecified one.
    """
    row = _fetch_audit_row(conn, audit_id)
    current_status = row[1]
    if current_status in ("queued", "running"):
        conn.execute(
            "UPDATE core.audits SET status = 'canceled', finished_at = now() WHERE audit_id = %s",
            (audit_id,),
        )
        conn.execute(
            "INSERT INTO ops.audit_progress (audit_id, kind, data) VALUES (%s, 'done', %s)",
            (audit_id, Json({"outcome": "canceled"})),
        )
        write_audit_log(
            conn,
            actor="anonymous",
            action="audit_canceled",
            subject=audit_id,
            detail={"previous_status": row[1]},
        )
        current_status = "canceled"
    return CancelResponse(audit_id=audit_id, status=current_status)


def _format_sse(event_id: int, kind: str, data: dict[str, Any]) -> bytes:
    payload = json.dumps(data, ensure_ascii=False)
    return f"id: {event_id}\nevent: {kind}\ndata: {payload}\n\n".encode()


def _sse_event_stream(dsn: str, audit_id: str, last_event_id: int) -> Iterator[bytes]:
    """Analysis 3 §4.7.4's own exact ordering rule: *listen first*, *then*
    read the archive, so a `NOTIFY` fired in between is never lost (it is
    simply still queued on this connection's `notifies()` buffer the first
    time `wait_for_notification` is called). Reuses B8's own generic
    `listen`/`wait_for_notification` (`tibyan.adapters.queue.postgres_queue`)
    against the `tibyan_progress` channel instead of the `tibyan_jobs` one
    they were originally proven against — the same real LISTEN/NOTIFY
    mechanism, a different channel, not a reimplementation.
    """
    with psycopg.connect(dsn, autocommit=True) as conn:
        listen(conn, "tibyan_progress")
        seen = last_event_id
        closed = False
        while not closed:
            rows = conn.execute(
                "SELECT id, kind, data FROM ops.audit_progress "
                "WHERE audit_id = %s AND id > %s ORDER BY id",
                (audit_id, seen),
            ).fetchall()
            for event_id, kind, data in rows:
                seen = event_id
                yield _format_sse(event_id, kind, data)
                if kind in ("done", "error"):
                    closed = True
            if closed:
                break
            status_row = conn.execute(
                "SELECT status FROM core.audits WHERE audit_id = %s", (audit_id,)
            ).fetchone()
            if status_row and status_row[0] not in ("queued", "running"):
                # The audit finished/was canceled without a `done` row ever
                # landing (should not happen once `finalize_audit`/`cancel`
                # both emit one, but a stream must still close rather than
                # hang forever if it somehow does).
                yield _format_sse(seen + 1, "done", {"outcome": status_row[0]})
                break
            woke = wait_for_notification(conn, timeout=15.0)
            if not woke:
                yield b": heartbeat\n\n"


@router.get("/audits/{audit_id}/stream")
def stream_audit(
    audit_id: str,
    request: Request,
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
) -> StreamingResponse:
    dsn: str = request.app.state.dsn
    with psycopg.connect(dsn, autocommit=True) as conn:
        _fetch_audit_row(conn, audit_id)
    start_from = int(last_event_id) if last_event_id else 0
    return StreamingResponse(
        _sse_event_stream(dsn, audit_id, start_from),
        media_type="text/event-stream",
        headers={
            "X-Accel-Buffering": "no",
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )


__all__ = ["router"]
