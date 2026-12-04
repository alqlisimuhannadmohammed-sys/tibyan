import { strings } from "../i18n/strings";

/**
 * Plain-Arabic explanations for the real `failure_code` values the worker
 * actually emits (grepped from `error={"code": ...}` call sites in
 * `apps/api/tibyan/worker/stages.py`, `apps/api/tibyan/worker/runner.py`
 * and `apps/api/tibyan/agent_api/stage_hooks.py`). A code not in this map
 * (a future one, or a test-only one) falls back to
 * `strings.status.genericStageFailure` — never an invented specific
 * reason for a code this map does not actually recognize.
 */
const FAILURE_REASON_AR: Record<string, string> = {
  lab_target_rejected: "تعذّر قبول هدف الفحص (بيئة المختبر).",
  invalid_claim_spec: "بيانات الادعاء المُدخلة غير مكتملة أو غير صالحة.",
  quote_not_found_in_document: "تعذّر تحقيق الاقتباس داخل نص الوثيقة.",
  llm_unavailable: "خدمة التحليل اللغوي غير متاحة حالياً.",
  pdf_render_failed: "تعذّر إصدار ملف التقرير (PDF).",
  seal_failed: "تعذّر توثيق الأدلة.",
  manifest_write_failed: "تعذّر كتابة بيان إعادة التشغيل.",
  all_capture_sessions_failed: "فشلت كل محاولات تشغيل المتصفح المعزول لرصد الموقع.",
  no_executor_for_stage: "هذه المرحلة غير مهيّأة للتنفيذ.",
  stage_executor_error: "حدث خطأ تقني أثناء تنفيذ هذه المرحلة.",
  policy_not_found: "تعذّر العثور على رابط سياسة الخصوصية على هذا الموقع.",
  worker_unavailable: "تعذّر إكمال الفحص: لم تتوفر خدمة الفحص لمعالجة هذا الطلب في الوقت المناسب.",
};

/** VERDICT-POWER-6 item A3: the one failure code with a dedicated
 * "حاول مرة أخرى" recovery action (reuses the existing rescan flow), since
 * it names a real, usually-transient infrastructure gap rather than
 * something about the target site itself. */
export const WORKER_UNAVAILABLE_CODE = "worker_unavailable";

export function failureReasonAr(failureCode: string | null | undefined): string {
  if (!failureCode) return strings.status.genericStageFailure;
  return FAILURE_REASON_AR[failureCode] ?? strings.status.genericStageFailure;
}

/** `fetch_policy` failing with this real code (`tibyan_scanner.capture.
 * policy_fetch.PolicyNotFoundError`, surfaced via `apps/scanner/
 * tibyan_scanner/__main__.py`'s `_run_fetch_policy` → `on_job_failed`
 * in `stage_hooks.py`) is the one case with a dedicated recovery UI
 * (manual policy URL + re-scan) rather than the plain generic failure
 * card. */
export const POLICY_NOT_FOUND_CODE = "policy_not_found";
