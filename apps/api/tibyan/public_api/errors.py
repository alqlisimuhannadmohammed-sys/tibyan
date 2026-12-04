"""RFC 9457 (`application/problem+json`) error model + the one closed error
code list this phase's REST surface may ever raise (Analysis 3 §4.7.1/§4.7.2
+ Analysis 6 §7.8.2/C14 — the literal union of both tables, since C14 is
named in B9's own PLAN.md scope). Every error this API returns comes from
`ApiError` or one of its subclasses below — there is no bare `HTTPException`
anywhere in `public_api` (see `app.py`'s exception handler), so "a closed
list of error codes" is enforced structurally, not just by convention.

I12 (`doc/spec/banned-phrases.md`'s two closed-violation/closed-voidness
rows — no automated legal-violation language) and I6 (no score/grade/risk
field, ever) both apply to every string and every field here, same as any
other response.
"""

from __future__ import annotations

from typing import Any, ClassVar, Literal

from pydantic import BaseModel

# The closed vocabulary. Each tuple is (http_status, neutral_detail). Text is
# taken verbatim from Analysis 3 §4.7.2 (lines naming the first six codes)
# and Analysis 6 §7.8.2/C14 (the remaining five) — never invented wording.
SPEC_ERROR_CODES: dict[str, tuple[int, str]] = {
    "target_blocked": (403, "لا يمكن فحص هذا العنوان لأسباب تتعلق بالأمان."),
    "authorization_required": (400, "يلزم الإقرار قبل بدء الفحص."),
    "recent_audit_exists": (409, "يوجد تدقيق حديث لهذا الموقع."),
    "rate_limited": (429, "بلغتَ حدّ الطلبات المسموح. حاول لاحقاً."),
    "no_scan_node_available": (503, "لا توجد عقدة فحص متاحة حالياً."),
    "lab_mode_disabled": (403, "وضع المختبر غير متاح في هذه البيئة."),
    # C14 (Analysis 6 §7.8.2, "الأربعة الأخيرة إضافة C14" + the fifth named
    # in the §9.1 table row itself, "unsupported_client_version").
    "validation_failed": (422, "تعذّر قبول الطلب؛ راجع الحقل المذكور."),
    "not_found": (404, "لم نجد هذا المورد."),
    "audit_not_ready": (409, "لم يكتمل هذا التدقيق بعد."),
    "internal_error": (500, "تعذّر إكمال الطلب. حاول مرة أخرى."),
    "unsupported_client_version": (426, "يلزم تحديث العميل قبل المتابعة."),
}

# NOT in any Analysis draft — a B9-session placeholder error for the bearer
# -token scheme this phase adds ahead of R3/R4's own real auth (see
# doc/ASSUMPTIONS.md, doc/DECISIONS.md#D-ENG-B9-2). Kept in a visibly
# separate dict so nothing can mistake it for a spec-derived code.
PLACEHOLDER_ERROR_CODES: dict[str, tuple[int, str]] = {
    "invalid_api_token": (401, "رمز الوصول غير صالح."),
    "authentication_required": (401, "يلزم تسجيل الدخول لعرض هذا المورد."),
}

ALL_ERROR_CODES: dict[str, tuple[int, str]] = {**SPEC_ERROR_CODES, **PLACEHOLDER_ERROR_CODES}

ErrorCode = Literal[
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
]


class ProblemDetail(BaseModel):
    """RFC 9457's own five members, `code` added as the closed-vocabulary
    discriminant the web/extension clients switch on (Analysis 3 §4.7.1:
    "أخطاء بصيغة application/problem+json... مع code من قائمة مغلقة").
    """

    type: str = "about:blank"
    title: str
    status: int
    detail: str
    instance: str | None = None
    code: ErrorCode
    # Present only for validation_failed (C14): which field, and a link for
    # recent_audit_exists — both real, structured extensions RFC 9457 §3.2
    # explicitly allows ("extension members").
    errors: list[dict[str, Any]] | None = None
    links: dict[str, str] | None = None
    retry_after_seconds: int | None = None


class ApiError(Exception):
    """Base for every error this API raises. Never raised directly —
    always through one of the named subclasses below, each pinned to
    exactly one closed code (so a new error path cannot silently invent a
    new code by passing an arbitrary string).
    """

    code: ClassVar[ErrorCode]

    def __init__(
        self,
        detail: str | None = None,
        *,
        errors: list[dict[str, Any]] | None = None,
        links: dict[str, str] | None = None,
        retry_after_seconds: int | None = None,
    ) -> None:
        status, default_detail = ALL_ERROR_CODES[self.code]
        self.status = status
        self.detail = detail or default_detail
        self.errors = errors
        self.links = links
        self.retry_after_seconds = retry_after_seconds
        super().__init__(self.detail)

    def to_problem(self, *, instance: str | None = None) -> ProblemDetail:
        status, _ = ALL_ERROR_CODES[self.code]
        return ProblemDetail(
            title=self.code,
            status=status,
            detail=self.detail,
            instance=instance,
            code=self.code,
            errors=self.errors,
            links=self.links,
            retry_after_seconds=self.retry_after_seconds,
        )


class TargetBlockedError(ApiError):
    code = "target_blocked"


class AuthorizationRequiredError(ApiError):
    code = "authorization_required"


class RecentAuditExistsError(ApiError):
    code = "recent_audit_exists"


class RateLimitedError(ApiError):
    code = "rate_limited"


class NoScanNodeAvailableError(ApiError):
    code = "no_scan_node_available"


class LabModeDisabledError(ApiError):
    code = "lab_mode_disabled"


class ValidationFailedError(ApiError):
    code = "validation_failed"


class NotFoundError(ApiError):
    code = "not_found"


class AuditNotReadyError(ApiError):
    code = "audit_not_ready"


class InternalError(ApiError):
    code = "internal_error"


class UnsupportedClientVersionError(ApiError):
    code = "unsupported_client_version"


class InvalidApiTokenError(ApiError):
    code = "invalid_api_token"


class AuthenticationRequiredError(ApiError):
    code = "authentication_required"


# Shared `APIRouter(responses=...)` value — every router in this phase
# documents the same RFC 9457 default error shape for every status code it
# does not override explicitly (DRY: one literal, not three copies).
PROBLEM_JSON_RESPONSES: dict[int | str, dict[str, object]] = {
    "default": {"model": ProblemDetail, "description": "RFC 9457 (application/problem+json)"}
}

__all__ = [
    "ALL_ERROR_CODES",
    "PROBLEM_JSON_RESPONSES",
    "PLACEHOLDER_ERROR_CODES",
    "SPEC_ERROR_CODES",
    "ApiError",
    "AuditNotReadyError",
    "AuthenticationRequiredError",
    "AuthorizationRequiredError",
    "ErrorCode",
    "InternalError",
    "InvalidApiTokenError",
    "LabModeDisabledError",
    "NoScanNodeAvailableError",
    "NotFoundError",
    "ProblemDetail",
    "RateLimitedError",
    "RecentAuditExistsError",
    "TargetBlockedError",
    "UnsupportedClientVersionError",
    "ValidationFailedError",
]
