"""`POST /api/v1/lens/submissions` (B11, Analysis 6 §8.6.2) — the one write
this phase's extension ("عدسة تبيان" / Tibyan Lens) may perform directly,
and only with the user's own explicit, per-submission consent (X5 "لا إرسال
دون معاينة"; the extension's own preview screen is the client-side half of
that rule, this route is the server-side half: it never infers consent from
anything but the request body itself).

I11, enforced here structurally, not by comment: this handler calls
`tibyan.adapters.db.lens.insert_lens_submission` ONLY — it never touches
`core.audits`, `core.claims`, `core.verdicts`, or any table a gate reads.
There is no code path from this function into
`tibyan.worker.pipeline`/`tibyan.domain.gates` at all.
"""

from __future__ import annotations

import hashlib

import psycopg
from fastapi import APIRouter, Depends, Header

from tibyan.adapters.db.lens import insert_lens_submission
from tibyan.public_api.deps import get_conn
from tibyan.public_api.errors import PROBLEM_JSON_RESPONSES, UnsupportedClientVersionError
from tibyan.public_api.routes_meta import MIN_EXTENSION_VERSION, SUPPORTED_ACK_VERSIONS
from tibyan.public_api.schemas import (
    LensSubmissionLinks,
    LensSubmissionRequest,
    LensSubmissionResponse,
)

router = APIRouter(prefix="/api/v1/lens", tags=["lens"], responses=PROBLEM_JSON_RESPONSES)


def _parse_version(v: str) -> tuple[int, ...]:
    try:
        return tuple(int(p) for p in v.split("."))
    except ValueError:
        return (0,)


def _client_version_supported(v: str) -> bool:
    """§8.6.2: "يتحقق الخادم من GET /meta (الحد الأدنى المدعوم)". `0.0.0`
    (`routes_meta.MIN_EXTENSION_VERSION`'s own documented placeholder value,
    "لا إضافة بعد") is a real floor already, not skipped — any non-negative
    version compares `>=` it.
    """
    return _parse_version(v) >= _parse_version(MIN_EXTENSION_VERSION)


@router.post("/submissions", response_model=LensSubmissionResponse, status_code=201)
def create_lens_submission(
    body: LensSubmissionRequest,
    conn: psycopg.Connection = Depends(get_conn),
    install_token: str = Header(..., alias="X-Install-Token"),
) -> LensSubmissionResponse:
    if not _client_version_supported(body.client_version):
        raise UnsupportedClientVersionError()
    if body.consent_ack_version not in SUPPORTED_ACK_VERSIONS:
        raise UnsupportedClientVersionError(
            detail="نسخة نص الإقرار غير مدعومة؛ حدِّث الإضافة.",
        )
    install_token_fp = hashlib.sha256(install_token.encode("utf-8")).digest()
    submission_id = insert_lens_submission(
        conn,
        origin=body.origin,
        policy_url=body.policy_url,
        observed_domains=body.observed_domains,
        client_version=body.client_version,
        client_flags=body.client_flags.model_dump(),
        consent_ack_version=body.consent_ack_version,
        install_token_fp=install_token_fp,
    )
    return LensSubmissionResponse(
        submission_id=submission_id,
        links=LensSubmissionLinks.model_validate(
            {"self": f"/api/v1/lens/submissions/{submission_id}"}
        ),
    )


__all__ = ["router"]
