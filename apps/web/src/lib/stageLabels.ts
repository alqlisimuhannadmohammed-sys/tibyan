/**
 * Arabic display labels for the real pipeline stage keys the worker emits
 * (`apps/api/tibyan/worker/stages.py`'s own `apply_stage_once(... stage=
 * "<key>" ...)` call sites, confirmed by grepping that module plus
 * `apps/api/tibyan/worker/dag.py`'s `SCANNER_STAGES`/`HARD_FAILURE_STAGES`/
 * `DEAD_END_ON_FAILURE_STAGES` sets and `apps/api/tibyan/agent_api/
 * stage_hooks.py`). This is a *display* mapping only — the real `stage`
 * string from `StageInfo.stage` is never rewritten or invented; a key this
 * map does not recognize (a future stage, a typo, a test fixture) still
 * renders honestly via `stageLabelAr`'s fallback to the raw key, never a
 * fabricated Arabic phrase.
 */
const STAGE_LABELS_AR: Record<string, string> = {
  validate_target: "التحقق من العنوان وضوابط الحماية",
  fetch_policy: "جلب سياسة الخصوصية",
  run_sessions: "تشغيل المتصفح المعزول ورصد الاتصالات",
  extract_claims: "استخراج الادعاءات الحرفية",
  enrich_entities: "تحديد الجهات",
  analyze_behavior: "تحليل السلوك",
  match: "مطابقة الادعاءات بالأدلة",
  gate: "تطبيق بوابات الحكم",
  build_graph: "بناء سجل الأدلة المترابط",
  build_report: "إصدار التقرير",
  render_pdf: "إصدار التقرير",
  seal_evidence: "توثيق الأدلة",
  finalize: "إصدار التقرير",
};

/** Real `stage` key → Arabic label, falling back to the raw key itself
 * (never a made-up phrase) when the key is not one of the mapped ones
 * above. */
export function stageLabelAr(stage: string): string {
  return STAGE_LABELS_AR[stage] ?? stage;
}

/** UI-THEME item 1: the full real pipeline order (same keys as
 * `STAGE_LABELS_AR`, deduped where one Arabic label covers several real
 * stage codes e.g. build_report/render_pdf/finalize all show "إصدار
 * التقرير") -- used to render every stage as a numbered step even before
 * the live `stages[]` array from the API has reached it yet (shown as
 * "في الانتظار"), never inventing a stage the backend doesn't have. */
export const STAGE_ORDER: readonly string[] = [
  "validate_target",
  "fetch_policy",
  "run_sessions",
  "extract_claims",
  "seal_evidence",
  "enrich_entities",
  "analyze_behavior",
  "match",
  "gate",
  "build_graph",
  "build_report",
  "render_pdf",
  "finalize",
];
