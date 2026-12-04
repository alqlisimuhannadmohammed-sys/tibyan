"""Pydantic request/response models (Analysis 3 §4.5.1: "`public_api/` #
routers + schemas (Pydantic)"). **I6 applies to every model in this file**:
no `score`/`grade`/`rating`/`risk` field, ever — verified structurally by
`apps/api/tests/test_public_api_openapi.py::test_no_score_field_anywhere`,
which walks the live OpenAPI schema itself, not just this source file.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, field_validator

# ===== /audits (create) =====


class AuthorizationAck(BaseModel):
    """The user's acknowledgement of the fixed-text usage disclosure
    (Analysis 3 §4.7.2's request example: `{"ack_version", "accepted"}`).
    """

    ack_version: str
    accepted: bool


class DocumentsIn(BaseModel):
    policy_url: str | None = None
    # B33: bounded -- a user-pasted policy must stay well under any real
    # privacy policy's actual length (the longest ones run a few hundred
    # KB of plain text); unbounded accepted gigabytes of pasted text would
    # otherwise reach segmentation/extraction with no cap at all.
    policy_text: str | None = Field(default=None, max_length=500_000)


class CreateAuditLiveRequest(BaseModel):
    """`mode="live"` (the default) — a real target URL, checked against
    `core.authorized_domains` before anything is enqueued (I8 applied at
    the API layer, same principle B7 already applies before any fetch).
    """

    mode: Literal["live"] = "live"
    url: str
    documents: DocumentsIn = Field(default_factory=DocumentsIn)
    scan_profile: str = "sa_visitor_v1"
    allow_fallback_vantage: bool = False
    authorization: AuthorizationAck
    # `core.audits.source` (0002_core.sql's own closed CHECK list:
    # 'web'/'lens'/'api'/'ci_self_check'). B9 hardcoded this to 'api' for
    # every caller; B11 is the first real caller that is NOT the generic
    # API client (the extension, "Send to Tibyan" / EXT-02), so this field
    # is added here rather than guessed from a header — the caller states
    # its own identity explicitly. Default unchanged from B9's behavior.
    source: Literal["web", "lens", "api"] = "api"
    # Analysis 6 §8.6.1 (C18): an optional hint linking this audit back to a
    # `POST /api/v1/lens/submissions` row the extension already sent. Never
    # read by any gate/evidence-coverage query (I11) — stored only inside
    # `core.audits.scan_profile` (the existing free-form jsonb field) for
    # R1 display purposes; a dedicated FK column is deferred to R3 per
    # doc/OPEN_QUESTIONS.md, matching this phase's own additive-only rule
    # for core.* tables.
    lens_submission_id: str | None = None

    @field_validator("url")
    @classmethod
    def _url_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("url must not be blank")
        return v


class CreateAuditLabRequest(BaseModel):
    """`mode="lab"` — the literal shape `tibyan.worker.orchestrator.
    create_lab_audit` already accepts, exposed over HTTP rather than
    reimplemented. Only reachable when `TIBYAN_LAB_MODE_ENABLED=1`
    (`lab_mode_disabled`, 403, otherwise) — the same env-gated switch the
    scanner package already uses for its own `*.lab` exception (B6/B7).
    Production code, this module included, never imports B6's lab-site
    generator package directly (the structural isolation contract forbids
    that); `create_lab_audit` itself does not either, per its own docstring.
    """

    mode: Literal["lab"]
    etld1: str
    site_url: str
    # B29 Part A/A4: `policy_url`/`claim` are now both optional — the E1
    # path (real claim extraction from a fetched policy, no ground-truth
    # claim fixture) needs neither: `policy_url` absent triggers A1's real
    # link-discovery from `site_url`, and `claim` absent is exactly the
    # signal `tibyan.worker.stages.run_validate_target` reads to skip the
    # old fixture-claim requirement. The pre-existing fixture-lab path
    # (both given) is completely unchanged.
    policy_url: str | None = None
    policy_text: str | None = Field(default=None, max_length=500_000)
    claim: dict[str, Any] | None = None
    authorization: AuthorizationAck


CreateAuditRequest = Annotated[
    CreateAuditLiveRequest | CreateAuditLabRequest, Field(discriminator="mode")
]


class AuditLinks(BaseModel):
    self_: str = Field(alias="self")
    stream: str
    report: str | None = None
    coverage: str | None = None
    consent_matrix: str | None = None
    graph: str | None = None
    bundle: str | None = None
    observations: str | None = None
    report_pdf: str | None = None

    model_config = {"populate_by_name": True}


class AuditCreatedResponse(BaseModel):
    audit_id: str
    status: str
    vantage_pool: str
    links: AuditLinks


# ===== GET /audits/{id} =====


class StageInfo(BaseModel):
    """C19 (Analysis 6 §9.1): "`GET /audits/{id}` يشمل `stages[]` (الاسم،
    الحالة، رمز الفشل، الأثر المسمّى)".
    """

    stage: str
    status: str
    failure_code: str | None = None
    # B36: for `fetch_policy` specifically, a stable, closed hint the UI can
    # switch on without parsing `failure_code` strings itself -- derived
    # from `failure_code` at the API layer (never a second, independent
    # vocabulary; see `_FETCH_POLICY_CAUSE` in routes_audits.py): "dns_failure"
    # (the host does not resolve), "blocked" (reachable but refused/bot-walled),
    # "no_link" (reachable, nothing discoverable), or `None` for every other
    # stage/outcome.
    cause: str | None = None
    # B36: a plain-Arabic, human-readable explanation for the one failure
    # code most worth a friendly UI state (`policy_not_found` today) — read
    # straight from `core.audit_stages.error.detail_ar` when present, never
    # invented at this layer.
    detail_ar: str | None = None
    named_impact: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None


class AuditStatusResponse(BaseModel):
    audit_id: str
    status: str
    mode: str
    source: str
    vantage_pool: str
    stages: list[StageInfo]
    # Per-kind counts, NEVER a sum/total (I6 — a total next to six judgment
    # kinds reads exactly like the banned composite score).
    verdict_counts: dict[str, int]
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    links: AuditLinks
    # B33: how many OTHER audits are still ahead of this one in the real
    # queue (`status='queued'`, created earlier) -- `None` once this audit
    # itself is no longer `queued` (nothing meaningful to report: it is
    # already running or finished). Never a score/estimate of time, just a
    # real, honest count of real rows.
    queue_position: int | None = None


class AuditListItem(BaseModel):
    audit_id: str
    status: str
    mode: str
    target_etld1: str
    created_at: datetime
    links: AuditLinks


class AuditListPage(BaseModel):
    items: list[AuditListItem]
    next_cursor: str | None = None


# ===== /audits/{id}/claims =====


class LabeledCode(BaseModel):
    code: str
    label_ar: str
    label_en: str


class ClaimOut(BaseModel):
    claim_id: str
    seq: int
    quote: dict[str, Any]  # {text_original, document_id, span: [start, end]}
    verifiability: str
    condition: str
    language: str
    claim_type: str
    polarity: str
    modality: str
    actions: list[str]
    data_categories: list[str]
    vagueness_flags: list[LabeledCode] = Field(default_factory=list)


class ClaimsPage(BaseModel):
    items: list[ClaimOut]
    next_cursor: str | None = None


# ===== /audits/{id}/verdicts =====


class VerdictSummaryOut(BaseModel):
    verdict_id: str
    verdict: str
    label_ar: str
    label_en: str
    ceiling: str
    direction: str
    claim_id: str | None = None
    created_at: datetime


class VerdictsPage(BaseModel):
    items: list[VerdictSummaryOut]
    next_cursor: str | None = None


class GateConditionOut(BaseModel):
    """C17 (Analysis 6 §9.1/§7.7.2): one row of a verdict's real
    `gate_checklist[]` — see `tibyan.domain.gate_checklist.
    GateConditionCheck`, which this mirrors field-for-field. `satisfied`
    is `None` for "لا ينطبق" (a condition this verdict's gate never needed,
    e.g. purpose-attribution for a claim that is not purpose-bound).
    """

    code: str
    label_ar: str
    satisfied: bool | None


class ReportVerdictOut(VerdictSummaryOut):
    """B15a (C17): adds the real, server-computed `gate_checklist[]`/
    `caveats[]` this report's verdicts carry — reduced directly from the
    same `core.verdicts.g_*`/`limitations` columns the DB's own
    `i1_direct`/`potential_gate`/`consistent_gate`/`missing_gate` CHECK
    constraints already enforce (`tibyan.domain.gate_checklist`), never a
    second judgment. `sentence_ar` (C17's third field) is NOT included yet
    — composing it needs the claim quote/entity name/session counts this
    endpoint does not currently join in (`doc/OPEN_QUESTIONS.md`), a real,
    disclosed remaining gap, not a silent omission.
    """

    gate_checklist: list[GateConditionOut] = Field(default_factory=list)
    caveats: list[LabeledCode] = Field(default_factory=list)


class ReportOut(BaseModel):
    """`GET /audits/{id}/report` (B12b `#42`, extended B15a for C17's
    `gate_checklist[]`/`caveats[]` — see `ReportVerdictOut`). This exposes
    the real rows `run_build_report` (`tibyan.worker.stages`) already
    computed and inserted into `core.reports`, plus the same real verdict
    summaries `GET /audits/{id}/verdicts` already serves (now with the
    added checklist/caveats), so `AuditLinks.report` resolves to real data
    instead of a 404.
    """

    audit_id: str
    format: str
    template_version: str
    sha256_hex: str
    created_at: datetime
    verdicts: list[ReportVerdictOut]


class CoverageRowOut(BaseModel):
    """One `core.coverage` row (EVD-07, Analysis 5 §6.12). `num`/`den` are
    a fraction, never collapsed into a percentage or a coloured value here
    (I6) — §6.12.4's own rule ("den=0 يُخزَّن 0/0 ويُعرض لا ينطبق") is a
    rendering decision for the caller, not something this model hides by
    special-casing zero.
    """

    metric: str  # claim | event | identity
    scope: str  # all | zero_action
    verif_class: str | None = None  # A | B, only for metric='claim' detail rows
    num: int
    den: int
    detail: dict[str, Any]


class CoverageOut(BaseModel):
    audit_id: str
    ruleset_version: str
    rows: list[CoverageRowOut]


# ===== /consent-matrix (B22, CON-04/CON-06) =====


class ConsentMatrixCellOut(BaseModel):
    """One `core.consent_matrix_cells` row — CON-06's "مصفوفة حالات
    الموافقة" cell. `cell_state` is one of the five closed states Analysis
    6 §7.7.7 defines (`observed`/`not_observed`/`not_tested`/
    `invalid_session`/`out_of_claim_scope`); never a score/percentage (I6).
    The `not_observed`/`not_tested` distinction is load-bearing — never
    collapse the two when rendering (Analysis's own words: "هو لب
    الإحجام").
    """

    consent_state: str
    cell_state: str
    observed_sessions: int
    valid_sessions: int
    invalid_reasons: list[str] = []


class ConsentMatrixRowOut(BaseModel):
    row_key: str  # target_etld1:event_type:sorted(identifier_classes)
    cells: list[ConsentMatrixCellOut]


class ConsentPersistenceOut(BaseModel):
    """One `core.consent_persistence_checks` row — CON-04's "ثبات الرفض"
    comparison of a row's `after_reject` cell against its
    `reload_after_reject` cell. `outcome` is one of `honored`/`recurred`/
    `cannot_determine` — never a pass/fail verdict word (this is a
    descriptive comparison, not one of the six closed verdicts, I6)."""

    row_key: str
    outcome: str
    reason: str


class ConsentMatrixOut(BaseModel):
    audit_id: str
    ruleset_version: str
    rows: list[ConsentMatrixRowOut]
    persistence_checks: list[ConsentPersistenceOut]


# ===== /graph (B14, EVD-02) =====


class GraphNodeOut(BaseModel):
    """One `core.graph_nodes` row. `kind`/`ref_id` are the closed
    vocabulary + the real identifier of the underlying row (a claim_id, an
    event_id, an etld1, ...) — never a score/weight/strength field
    anywhere on a node (I6), and never an `observation` kind (I18)."""

    node_id: str
    kind: str
    ref_id: str
    label: str | None = None


class GraphEdgeOut(BaseModel):
    """One `core.graph_edges` row, referencing two `GraphNodeOut.node_id`
    values already present in the same `GraphOut.nodes` list. `type` is one
    of the eleven closed relation kinds (`QUOTED_FROM`, `SUPPORTS`,
    `CONTRADICTS`, ... — `core.graph_edges.type`'s own CHECK list); never a
    numeric "strength"/"weight" (I6)."""

    src: str
    dst: str
    type: str


class GraphOut(BaseModel):
    audit_id: str
    nodes: list[GraphNodeOut]
    edges: list[GraphEdgeOut]


# ===== /observations (Stage 1 quick-fix #7, D9/AC-7.5 Zero-Action Egress
# + Analysis 2 §3.13's wider ObservationType catalog) =====


class ObservationOut(BaseModel):
    """One real `core.observations` row (B2/B3 schema). `type` is one of the
    closed `ObservationTypes` codes (`packages/schemas/src/schema/taxonomy/
    observation-types.schema.json`, I17) — kept as plain `str` here rather
    than the generated enum so an unrecognized future taxonomy version is
    served as-is (fail-open on display, never a 500) instead of this
    pure-read endpoint rejecting a row it cannot help having.

    I18: this model and its endpoint are read-only display only —
    `core.observations` carries no FK to/from `core.verdicts`/`core.matches`
    and this endpoint never joins across that boundary, matching the
    table's own schema comment.
    """

    observation_id: str
    type: str
    payload: dict[str, Any]
    limitations: list[str]
    created_at: str


class ObservationsOut(BaseModel):
    audit_id: str
    rows: list[ObservationOut]


class EvidenceEntityOut(BaseModel):
    name: str | None = None
    confidence: str | None = None


class EvidenceItemOut(BaseModel):
    event_id: int
    session_flow: str | None = None
    consent_state: str | None = None
    entity: EvidenceEntityOut
    evidence_level: int | None = None
    initiator_chain: list[Any] = Field(default_factory=list)
    role: str


class HumanReviewOut(BaseModel):
    state: str = "unreviewed"
    reason_code: str | None = None
    comment: str | None = None


class RegulatoryRefOut(BaseModel):
    law_name: str
    article_ref: str | None = None
    excerpt: str
    source_url: str | None = None
    # REG-03 (B16, Analysis 6 §7.7.9: "ورابط المصدر، وتاريخ التحقق") — the
    # human verification date `ref.legal_refs.verified_at` requires at the
    # schema level (NOT NULL); always present on a real row, never invented.
    verified_at: str


class RegulatoryRelevanceOut(BaseModel):
    topic: str
    # REG-03 ("لكل موضوع: عنوانه") — `ref.legal_topics.label_ar` for this
    # topic_id. `None` only in the defensive case `tibyan.domain.regulatory.
    # topic_labels_ar` itself documents (cannot happen against a real
    # database: `ref.topic_map.topic_id` is a FK to `ref.legal_topics`).
    topic_label_ar: str | None = None
    # REG-03: possibly empty — a matched topic with no documented reference
    # yet (Analysis 6 §7.7.9's "لا مرجع منظّم موثّق بعد لهذا الموضوع في
    # قاعدتنا"), never omitted just because it has nothing to cite.
    refs: list[RegulatoryRefOut]


class VerdictDetailOut(BaseModel):
    """Per Analysis 3 §4.7.2's own worked example, minus every field that
    example does not actually have a real source for yet in this phase
    (regulatory_relevance is a real, possibly-empty query — never padded).
    """

    verdict_id: str
    verdict: str
    label_ar: str
    label_en: str
    ceiling: str
    direction: str
    claim: dict[str, Any] | None = None
    evidence: list[EvidenceItemOut]
    unmet_conditions: list[LabeledCode]
    limitations: list[LabeledCode]
    ambiguity_basis: list[LabeledCode] = Field(default_factory=list)
    human_review: HumanReviewOut
    regulatory_relevance: list[RegulatoryRelevanceOut]


class CancelResponse(BaseModel):
    audit_id: str
    status: str


# ===== /lens/submissions (B11, Analysis 6 §8.6.2) =====
#
# I11: this is "user evidence" ONLY — it is never joined into any
# `core.verdicts`/`core.verdict_evidence` query, and there is no field here
# (or anywhere in `evid.lens_submissions`) a gate could read as a claim or
# an event. `tibyan.domain.gates`/`predicates` have no parameter shaped like
# this model at all (see `test_lens_i11_isolation.py`).


class LensClientFlags(BaseModel):
    incognito: bool = False
    blockers_detected: bool = False
    truncated: bool = False


class LensSubmissionRequest(BaseModel):
    """`POST /api/v1/lens/submissions` — Analysis 6 §8.6.2's literal field
    table. `user_events_redacted[]` (live monitoring, EXT-04) is R3 and not
    accepted here; this phase only ever builds the R1 "الأساسي" submission
    (observed_domains from the current page only, never browsing history).
    """

    client_version: str
    origin: str
    policy_url: str | None = None
    observed_domains: list[str] = Field(default_factory=list)
    consent_ack_version: str
    client_flags: LensClientFlags = Field(default_factory=LensClientFlags)

    @field_validator("origin")
    @classmethod
    def _origin_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("origin must not be blank")
        return v

    @field_validator("policy_url")
    @classmethod
    def _policy_url_no_query_or_fragment(cls, v: str | None) -> str | None:
        # §8.6.2: "بلا استعلام ولا جزء (`?` و`#`) افتراضياً" — the server
        # enforces this too, not only the extension's own preview builder,
        # so a non-conforming client cannot bypass it.
        if v and ("?" in v or "#" in v):
            raise ValueError("policy_url must not contain a query string or fragment")
        return v

    @field_validator("observed_domains")
    @classmethod
    def _domains_not_blank(cls, v: list[str]) -> list[str]:
        if any(not d.strip() for d in v):
            raise ValueError("observed_domains entries must not be blank")
        return v


class LensSubmissionLinks(BaseModel):
    self_: str = Field(alias="self")

    model_config = {"populate_by_name": True}


class LensSubmissionResponse(BaseModel):
    submission_id: str
    links: LensSubmissionLinks


# ===== /meta (C13) =====


class RateLimitMeta(BaseModel):
    max_requests: int
    window_seconds: int


class MetaResponse(BaseModel):
    taxonomy_version: str
    ruleset_version: str
    supported_ack_versions: list[str]
    min_extension_version: str
    rate_limits: dict[str, RateLimitMeta]


# ===== /audits/{id}/report-view (REPORT-REWRITE) =====
#
# The exact same structured content `tibyan_renderer.render` lays out into
# the PDF (`tibyan.public_api.report_view.build_report_view`'s own return
# value, converted to JSON here) — so the on-screen report and the
# downloaded PDF can never drift apart (the whole point of this rewrite).


class ReportLabeledCodeOut(BaseModel):
    code: str
    label_ar: str


class ReportQuoteOut(BaseModel):
    text_original: str
    text_context: str | None = None
    gloss_ar: str | None = None


class ReportVerdictCountOut(BaseModel):
    kind: str
    label_ar: str
    count: int
    meaning_ar: str
    highlighted: bool


class ReportFindingOut(BaseModel):
    verdict_id: str
    kind: str
    label_ar: str
    quote: ReportQuoteOut | None = None
    observed_ar: str
    meaning_ar: str
    confidence_ar: str
    finding_limitations: list[ReportLabeledCodeOut] = Field(default_factory=list)


class ReportInsufficientRowOut(BaseModel):
    topic_ar: str
    quote: ReportQuoteOut
    reason_ar: str


class ReportGlobalLimitsOut(BaseModel):
    sentences_ar: list[str]
    codes: list[ReportLabeledCodeOut] = Field(default_factory=list)


class ReportHeaderOut(BaseModel):
    site_domain: str
    site_url: str
    policy_url: str | None = None
    policy_source_ar: str
    generated_at_ar: str
    audit_id_short: str


class ReportCoverageBucketOut(BaseModel):
    label_ar: str
    count: int


class ReportSummaryOut(BaseModel):
    outcome: str
    outcome_text_ar: str
    guidance_ar: str
    claims_analyzed: int
    claims_breakdown_ar: str | None = None
    coverage_sentence_ar: str | None = None
    coverage_buckets: list[ReportCoverageBucketOut] = Field(default_factory=list)
    verdict_counts: list[ReportVerdictCountOut]


class ReportAppendixOut(BaseModel):
    audit_id: str
    mode: str
    template_version: str
    sha256_hex: str
    created_at_ar: str
    codes_glossary: list[ReportLabeledCodeOut] = Field(default_factory=list)
    terms_glossary: list[list[str]]
    methodology_ar: str


class ReportScopeOut(BaseModel):
    pages_opened: int
    visitor_state_ar: str
    duration_ar: str | None = None
    segments_analyzed_ar: str | None = None


class ReportExternalPartyOut(BaseModel):
    domain: str
    organisation_ar: str | None = None
    is_first_party: bool
    connections: int


class ReportWhatWeObservedOut(BaseModel):
    parties: list[ReportExternalPartyOut] = Field(default_factory=list)
    cookie_count: int
    local_storage_count: int


class ReportViewOut(BaseModel):
    header: ReportHeaderOut
    summary: ReportSummaryOut
    findings: list[ReportFindingOut]
    insufficient: list[ReportInsufficientRowOut]
    global_limits: ReportGlobalLimitsOut
    appendix: ReportAppendixOut
    is_demo_sample: bool = False
    scope: ReportScopeOut | None = None
    what_we_observed: ReportWhatWeObservedOut | None = None
    action_guidance: list[str] = Field(default_factory=list)


__all__ = [
    "AuditCreatedResponse",
    "AuditLinks",
    "AuditListItem",
    "AuditListPage",
    "AuditStatusResponse",
    "AuthorizationAck",
    "CancelResponse",
    "ClaimOut",
    "ClaimsPage",
    "CreateAuditLabRequest",
    "CreateAuditLiveRequest",
    "CreateAuditRequest",
    "DocumentsIn",
    "EvidenceEntityOut",
    "EvidenceItemOut",
    "GateConditionOut",
    "HumanReviewOut",
    "LabeledCode",
    "LensClientFlags",
    "LensSubmissionLinks",
    "LensSubmissionRequest",
    "LensSubmissionResponse",
    "MetaResponse",
    "RateLimitMeta",
    "RegulatoryRefOut",
    "RegulatoryRelevanceOut",
    "ReportAppendixOut",
    "ReportCoverageBucketOut",
    "ReportExternalPartyOut",
    "ReportFindingOut",
    "ReportGlobalLimitsOut",
    "ReportHeaderOut",
    "ReportInsufficientRowOut",
    "ReportLabeledCodeOut",
    "ReportQuoteOut",
    "ReportScopeOut",
    "ReportSummaryOut",
    "ReportVerdictCountOut",
    "ReportVerdictOut",
    "ReportViewOut",
    "ReportWhatWeObservedOut",
    "StageInfo",
    "VerdictDetailOut",
    "VerdictSummaryOut",
    "VerdictsPage",
]
