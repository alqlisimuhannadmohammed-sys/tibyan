"""`GET /api/v1/meta` — C13 (Analysis 6 §9.1): "نسخ التصنيف والقواعد، نسخ
الإقرار المدعومة، الحدّ الأدنى لإصدار الإضافة، حدود المعدل المعلنة" —
"يحتاجها الموقع والإضافة للتوافق، وتمنع تثبيت نص الإقرار في الخادم وحده".
"""

from __future__ import annotations

from fastapi import APIRouter

from tibyan.public_api.deps import RATE_LIMIT_MAX_REQUESTS, RATE_LIMIT_WINDOW_SECONDS
from tibyan.public_api.errors import PROBLEM_JSON_RESPONSES
from tibyan.public_api.schemas import MetaResponse, RateLimitMeta
from tibyan.worker.orchestrator import TAXONOMY_VERSION

router = APIRouter(prefix="/api/v1", tags=["meta"], responses=PROBLEM_JSON_RESPONSES)

# `authorization.ack_version` texts this server accepts (Analysis 3
# §4.7.2's request example uses "2025-1" literally) — a real
# multi-version acknowledgement history is R3+ (reviewer/legal sign-off),
# not invented here. "2026-1-open-targets" (B35, OWNER DECISION,
# doc/DECISIONS.md) is the new wording for open-target mode: the user
# confirms the scan is for demonstrating the model and accepts
# responsibility for the requested scan. Both stay accepted -- an older
# client still sending "2025-1" must keep working.
SUPPORTED_ACK_VERSIONS = ("2025-1", "2026-1-open-targets")
MIN_EXTENSION_VERSION = "0.0.0"  # no extension exists yet (B11) — placeholder, not a real floor


@router.get("/meta", response_model=MetaResponse)
def get_meta() -> MetaResponse:
    return MetaResponse(
        taxonomy_version=TAXONOMY_VERSION,
        ruleset_version="b8-thin-slice",
        supported_ack_versions=list(SUPPORTED_ACK_VERSIONS),
        min_extension_version=MIN_EXTENSION_VERSION,
        rate_limits={
            "POST /api/v1/audits": RateLimitMeta(
                max_requests=RATE_LIMIT_MAX_REQUESTS, window_seconds=RATE_LIMIT_WINDOW_SECONDS
            )
        },
    )


__all__ = ["router"]
