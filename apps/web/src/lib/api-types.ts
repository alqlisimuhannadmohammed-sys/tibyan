/**
 * Response/request DTO shapes for `apps/api/tibyan/public_api/schemas.py`
 * (B9's real, already-built REST surface — read directly from that file,
 * not assumed). These are API-envelope types, which is why they live here
 * rather than in `@tibyan/schemas`: that package generates the *domain*
 * object schemas (Claim/Event/Entity/Verdict/Manifest), and every closed
 * vocabulary field below imports its real enum type from there instead of
 * re-declaring it (DRY — CLAUDE.md's single-source-of-truth rule).
 */
import type {
  LimitationCodes,
  UnmetConditionCodes,
  VerdictCeiling,
  VerdictKind,
} from "@tibyan/schemas";

export interface AuthorizationAck {
  ack_version: string;
  accepted: boolean;
}

export interface DocumentsIn {
  policy_url?: string | null;
  policy_text?: string | null;
}

export interface CreateAuditLiveRequest {
  mode: "live";
  url: string;
  documents?: DocumentsIn;
  scan_profile?: string;
  allow_fallback_vantage?: boolean;
  authorization: AuthorizationAck;
}

export interface CreateAuditLabRequest {
  mode: "lab";
  etld1: string;
  site_url: string;
  policy_url: string;
  claim: Record<string, unknown>;
  authorization: AuthorizationAck;
}

export type CreateAuditRequest = CreateAuditLiveRequest | CreateAuditLabRequest;

export interface AuditLinks {
  self: string;
  stream: string;
  report?: string | null;
  coverage?: string | null;
  graph?: string | null;
  bundle?: string | null;
}

export interface AuditCreatedResponse {
  audit_id: string;
  status: string;
  vantage_pool: string;
  links: AuditLinks;
}

export interface StageInfo {
  stage: string;
  status: string;
  failure_code?: string | null;
  named_impact?: string | null;
  started_at?: string | null;
  finished_at?: string | null;
}

export interface AuditStatusResponse {
  audit_id: string;
  status: string;
  mode: string;
  source: string;
  vantage_pool: string;
  stages: StageInfo[];
  /** Per-kind counts only — NEVER a sum/total (I6: a total beside six
   * independent judgment kinds reads exactly like the banned composite
   * score). The UI must not compute or display a sum of this map either. */
  verdict_counts: Partial<Record<VerdictKind, number>>;
  created_at: string;
  started_at?: string | null;
  finished_at?: string | null;
  links: AuditLinks;
  /** B33: real position in the real queue (other `queued` audits created
   * earlier) — only set while this audit is itself still `queued`. */
  queue_position?: number | null;
}

export interface AuditListItem {
  audit_id: string;
  status: string;
  mode: string;
  target_etld1: string;
  created_at: string;
  links: AuditLinks;
}

export interface AuditListPage {
  items: AuditListItem[];
  next_cursor?: string | null;
}

export interface LabeledCode {
  code: string;
  label_ar: string;
  label_en: string;
}

export interface ClaimOut {
  claim_id: string;
  seq: number;
  quote: { text_original: string; document_id: string; span: [number, number] };
  verifiability: string;
  condition: string;
  language: string;
  claim_type: string;
  polarity: string;
  modality: string;
  actions: string[];
  data_categories: string[];
  /** POL-08 (B17): the claim's own lexical vagueness flags, labeled. */
  vagueness_flags: LabeledCode[];
}

export interface ClaimsPage {
  items: ClaimOut[];
  next_cursor?: string | null;
}

export interface VerdictSummaryOut {
  verdict_id: string;
  verdict: VerdictKind;
  label_ar: string;
  label_en: string;
  ceiling: VerdictCeiling;
  direction: "forward" | "reverse";
  claim_id?: string | null;
  created_at: string;
}

export interface VerdictsPage {
  items: VerdictSummaryOut[];
  next_cursor?: string | null;
}

export interface EvidenceEntityOut {
  name?: string | null;
  confidence?: string | null;
}

export interface EvidenceItemOut {
  event_id: number;
  session_flow?: string | null;
  consent_state?: string | null;
  entity: EvidenceEntityOut;
  evidence_level?: number | null;
  initiator_chain: unknown[];
  role: string;
}

export interface HumanReviewOut {
  state: string;
  reason_code?: string | null;
  comment?: string | null;
}

export interface RegulatoryRefOut {
  law_name: string;
  article_ref?: string | null;
  excerpt: string;
  source_url?: string | null;
  /** REG-03 (B16): human verification date, always present on a real row. */
  verified_at: string;
}

export interface RegulatoryRelevanceOut {
  topic: string;
  /** REG-03 (B16): the topic's own Arabic label (`ref.legal_topics.label_ar`). */
  topic_label_ar?: string | null;
  /** REG-03 (B16): possibly empty — "matched, but no documented reference yet". */
  refs: RegulatoryRefOut[];
}

export interface VerdictDetailOut {
  verdict_id: string;
  verdict: VerdictKind;
  label_ar: string;
  label_en: string;
  ceiling: VerdictCeiling;
  direction: "forward" | "reverse";
  claim: {
    quote: ClaimOut["quote"];
    verifiability: string;
    condition: string;
    vagueness_flags: LabeledCode[];
  } | null;
  evidence: EvidenceItemOut[];
  unmet_conditions: LabeledCode[];
  limitations: LabeledCode[];
  /** POL-08/POL-09 (B17): non-empty exactly when `verdict === "ambiguous_disclosure"`. */
  ambiguity_basis: LabeledCode[];
  human_review: HumanReviewOut;
  regulatory_relevance: RegulatoryRelevanceOut[];
}

export interface CancelResponse {
  audit_id: string;
  status: string;
}

/** C17: one `core.verdicts` row's real, server-computed gate checklist
 * condition (`tibyan.domain.gate_checklist`) — never a second judgment. */
export interface GateConditionOut {
  code: string;
  label_ar: string;
  satisfied: boolean | null;
}

export interface ReportVerdictOut extends VerdictSummaryOut {
  gate_checklist: GateConditionOut[];
  caveats: LabeledCode[];
}

/** `GET /audits/{id}/report` (B12b `#42`, B15a, B32a). 404 until
 * `run_build_report` has written the real `core.reports` row. */
export interface ReportOut {
  audit_id: string;
  format: string;
  template_version: string;
  sha256_hex: string;
  created_at: string;
  verdicts: ReportVerdictOut[];
}

/** REPORT-REWRITE: `GET /audits/{id}/report-view` — the exact same
 * structured content `tibyan_renderer.render` lays out into the PDF
 * (`tibyan.public_api.report_view.build_report_view`). This page fetches
 * and renders this directly instead of recomputing its own grouping/
 * outcome-state logic, so the on-screen report and the downloaded PDF can
 * never drift apart. */
export interface ReportLabeledCodeOut {
  code: string;
  label_ar: string;
}

export interface ReportQuoteOut {
  text_original: string;
  text_context: string | null;
  gloss_ar: string | null;
}

export interface ReportHeaderOut {
  site_domain: string;
  site_url: string;
  policy_url: string | null;
  policy_source_ar: string;
  generated_at_ar: string;
  audit_id_short: string;
}

export interface ReportVerdictCountOut {
  kind: string;
  label_ar: string;
  count: number;
  meaning_ar: string;
  highlighted: boolean;
}

export interface ReportSummaryOut {
  outcome: "risks_observed" | "no_risks_observed" | "insufficient_evidence";
  outcome_text_ar: string;
  guidance_ar: string;
  claims_analyzed: number;
  /** Part C item 2: present only when at least one extracted claim never
   * reached any verdict (no predicate assigned under the current,
   * documented-draft predicate-assignment scope) — an honest breakdown,
   * never a silently-unexplained count gap. */
  claims_breakdown_ar: string | null;
  /** VERDICT-POWER-2 item 1: denominator is every extracted claim, split
   * into the 4 buckets below — never an estimate. */
  coverage_sentence_ar: string | null;
  coverage_buckets: ReportCoverageBucketOut[];
  verdict_counts: ReportVerdictCountOut[];
}

export interface ReportCoverageBucketOut {
  label_ar: string;
  count: number;
}

export interface ReportFindingOut {
  verdict_id: string;
  kind: string;
  label_ar: string;
  quote: ReportQuoteOut | null;
  observed_ar: string;
  meaning_ar: string;
  confidence_ar: string;
  finding_limitations: ReportLabeledCodeOut[];
}

export interface ReportInsufficientRowOut {
  topic_ar: string;
  quote: ReportQuoteOut;
  reason_ar: string;
}

export interface ReportGlobalLimitsOut {
  sentences_ar: string[];
  codes: ReportLabeledCodeOut[];
}

export interface ReportAppendixOut {
  audit_id: string;
  mode: string;
  template_version: string;
  sha256_hex: string;
  created_at_ar: string;
  codes_glossary: ReportLabeledCodeOut[];
  terms_glossary: string[][];
  methodology_ar: string;
}

export interface ReportScopeOut {
  pages_opened: number;
  visitor_state_ar: string;
  duration_ar: string | null;
  /** VERDICT-POWER phase 2: real segments-analysed sentence from this
   * audit's own extract_claims stage detail; null if unavailable. */
  segments_analyzed_ar: string | null;
}

export interface ReportExternalPartyOut {
  domain: string;
  organisation_ar: string | null;
  is_first_party: boolean;
  connections: number;
}

export interface ReportWhatWeObservedOut {
  parties: ReportExternalPartyOut[];
  cookie_count: number;
  local_storage_count: number;
}

export interface ReportViewOut {
  header: ReportHeaderOut;
  summary: ReportSummaryOut;
  findings: ReportFindingOut[];
  insufficient: ReportInsufficientRowOut[];
  global_limits: ReportGlobalLimitsOut;
  appendix: ReportAppendixOut;
  is_demo_sample: boolean;
  scope: ReportScopeOut | null;
  what_we_observed: ReportWhatWeObservedOut | null;
  action_guidance: string[];
}

/** `GET /audits/{id}/coverage` (EVD-07, Analysis 5 §6.12 — B13). One
 * `core.coverage` row: a bare fraction, never a percentage or a score (I6).
 * `den === 0` is a real, expected value meaning "لا ينطبق" (not applicable,
 * §6.12.4) — the UI must render that case explicitly, never as 0% or 100%. */
export interface CoverageRowOut {
  metric: "claim" | "event" | "identity";
  scope: "all" | "zero_action";
  verif_class?: "A" | "B" | null;
  num: number;
  den: number;
  detail: Record<string, unknown>;
}

export interface CoverageOut {
  audit_id: string;
  ruleset_version: string;
  rows: CoverageRowOut[];
}

/** `GET /audits/{id}/observations` (Stage 1 quick-fix #7, D9/AC-7.5 +
 * Analysis 2 §3.13's wider `ObservationType` catalog, I17/I18). `type` is
 * kept as plain `string` here (not the generated `ObservationTypes` union)
 * so an unrecognized future taxonomy version still renders — the UI falls
 * back to the raw code rather than crashing. I18: display-only, never a
 * judgment or a coverage count. */
export interface ObservationOut {
  observation_id: string;
  type: string;
  payload: Record<string, unknown>;
  limitations: string[];
  created_at: string;
}

export interface ObservationsOut {
  audit_id: string;
  rows: ObservationOut[];
}

/** `GET /audits/{id}/consent-matrix` (CON-04/CON-06, R2-SCOPE.md#B22).
 * `cell_state` is one of the five closed states Analysis 6 §7.7.7 defines —
 * never a score/percentage (I6). The `not_observed`/`not_tested`
 * distinction is load-bearing: never collapse the two when rendering. */
export interface ConsentMatrixCellOut {
  consent_state: "before" | "after_reject" | "reload_after_reject" | "after_accept";
  cell_state: "observed" | "not_observed" | "not_tested" | "invalid_session" | "out_of_claim_scope";
  observed_sessions: number;
  valid_sessions: number;
  invalid_reasons: string[];
}

export interface ConsentMatrixRowOut {
  row_key: string;
  cells: ConsentMatrixCellOut[];
}

/** CON-04's reject-persistence comparison — `outcome` is descriptive
 * (`honored`/`recurred`/`cannot_determine`), never one of the six closed
 * verdicts (I6: this is not a judgment). */
export interface ConsentPersistenceOut {
  row_key: string;
  outcome: "honored" | "recurred" | "cannot_determine";
  reason: string;
}

export interface ConsentMatrixOut {
  audit_id: string;
  ruleset_version: string;
  rows: ConsentMatrixRowOut[];
  persistence_checks: ConsentPersistenceOut[];
}

/** `GET /audits/{id}/graph` (EVD-02, R2-SCOPE.md#B14). One `core.
 * graph_nodes` row — `kind`/`ref_id` are the closed vocabulary + the real
 * identifier of the underlying row; `label` is a display hint only, never
 * a score/weight/strength (I6). */
export interface GraphNodeOut {
  node_id: string;
  kind:
    | "claim"
    | "event"
    | "entity"
    | "session"
    | "document"
    | "verdict"
    | "artifact"
    | "legal_ref"
    | "limitation"
    | "observation";
  ref_id: string;
  label?: string | null;
}

/** One `core.graph_edges` row. `type` is one of the eleven closed relation
 * kinds — never a numeric "strength"/"weight" (I6). */
export interface GraphEdgeOut {
  src: string;
  dst: string;
  type:
    | "QUOTED_FROM"
    | "OBSERVED_IN"
    | "SENT_TO"
    | "INITIATED_BY"
    | "IDENTIFIED_AS"
    | "SUPPORTS"
    | "CONTRADICTS"
    | "COVERED_BY"
    | "LIMITED_BY"
    | "RELEVANT_TO"
    | "REPRODUCED_IN";
}

export interface GraphOut {
  audit_id: string;
  nodes: GraphNodeOut[];
  edges: GraphEdgeOut[];
}

export interface RateLimitMeta {
  max_requests: number;
  window_seconds: number;
}

export interface MetaResponse {
  taxonomy_version: string;
  ruleset_version: string;
  supported_ack_versions: string[];
  min_extension_version: string;
  rate_limits: Record<string, RateLimitMeta>;
}

/** The six closed verdict kinds, in the fixed order CLAUDE.md names them
 * (no seventh, no ranking implied by this order — display order only). */
export const VERDICT_KIND_ORDER: VerdictKind[] = [
  "direct_contradiction",
  "potential_inconsistency",
  "missing_disclosure",
  "ambiguous_disclosure",
  "consistent",
  "insufficient_evidence",
];

/** One SSE event as the real `/audits/{id}/stream` endpoint frames it
 * (`routes_audits.py::_format_sse`): `event:` is always `"stage"` or
 * `"done"` (or `"error"` per that module's own fallback path), `data:` is
 * the JSON payload, `id:` is the real `ops.audit_progress.id` sequence
 * number used for `Last-Event-ID` resumption. */
export interface AuditProgressEvent {
  id: number;
  kind: "stage" | "done" | "error";
  data: Record<string, unknown>;
}

export type { LimitationCodes, UnmetConditionCodes, VerdictCeiling, VerdictKind };
