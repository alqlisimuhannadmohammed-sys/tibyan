/**
 * RFC 9457 (`application/problem+json`) client-side mirror of
 * `apps/api/tibyan/public_api/errors.py::ProblemDetail` — the exact field
 * set the real backend emits (`type`, `title`, `status`, `detail`,
 * `instance`, `code`, `errors`, `links`, `retry_after_seconds`), not an
 * invented shape. `code` is the closed vocabulary from
 * `errors.py::ALL_ERROR_CODES` (both `SPEC_ERROR_CODES` and the
 * explicitly-placeholder `PLACEHOLDER_ERROR_CODES` for the bearer-token
 * scheme, `doc/DECISIONS.md#D-ENG-B9-2`/`#D-OWNER-6`).
 */

export const PROBLEM_ERROR_CODES = [
  "target_blocked",
  "authorization_required",
  "recent_audit_exists",
  "rate_limited",
  "no_scan_node_available",
  "lab_mode_disabled",
  "validation_failed",
  "not_found",
  "audit_not_ready",
  "internal_error",
  "unsupported_client_version",
  "invalid_api_token",
  "authentication_required",
] as const;

export type ProblemErrorCode = (typeof PROBLEM_ERROR_CODES)[number];

export interface ProblemDetail {
  type: string;
  title: string;
  status: number;
  detail: string;
  instance?: string | null;
  code: ProblemErrorCode;
  errors?: Array<Record<string, unknown>> | null;
  links?: Record<string, string> | null;
  retry_after_seconds?: number | null;
}

/** Thrown by `lib/api.ts` for any non-2xx response. Carries the real,
 * parsed `ProblemDetail` body — never a synthesized message — so UI code
 * renders exactly what the server said. */
export class ApiProblemError extends Error {
  readonly problem: ProblemDetail;

  constructor(problem: ProblemDetail) {
    super(problem.detail);
    this.problem = problem;
    this.name = "ApiProblemError";
  }
}

/** A transport-level failure (network down, non-JSON body, etc.) — real,
 * but NOT a problem+json response from the server, so it is kept visibly
 * distinct from `ApiProblemError` rather than papered over as a fake
 * `internal_error` code the server never actually sent. */
export class ApiTransportError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ApiTransportError";
  }
}

/** Arabic copy for each closed code — neutral, no I12-banned legal
 * language, no I6-banned score/grade wording. Falls back to the server's
 * own `detail` text (already Arabic) when a code this client does not
 * recognise ever appears, rather than inventing a label. */
const CODE_LABELS_AR: Record<ProblemErrorCode, string> = {
  target_blocked: "هذا العنوان غير قابل للفحص",
  authorization_required: "يلزم الإقرار أولاً",
  recent_audit_exists: "يوجد تدقيق حديث لهذا الموقع",
  rate_limited: "بلغتَ حدّ الطلبات المسموح",
  no_scan_node_available: "لا توجد عقدة فحص متاحة حالياً",
  lab_mode_disabled: "وضع المختبر غير متاح في هذه البيئة",
  validation_failed: "تعذّر قبول الطلب",
  not_found: "لم نجد هذا المورد",
  audit_not_ready: "لم يكتمل هذا التدقيق بعد",
  internal_error: "تعذّر إكمال الطلب",
  unsupported_client_version: "يلزم تحديث العميل",
  invalid_api_token: "رمز الوصول غير صالح",
  authentication_required: "يلزم تسجيل الدخول لعرض هذا المورد",
};

export function problemTitleAr(problem: ProblemDetail): string {
  return CODE_LABELS_AR[problem.code] ?? problem.detail;
}
