"""Shared plumbing for every real HTTP-backed `LLMProvider` adapter
(Gemini/DeepSeek/Grok). Kept here instead of copy-pasted three times per
CLAUDE.md's DRY mandate ("الدوال المشتركة... في packages/tibyan-common
حصراً — مصدر واحد للحقيقة") — this is adapter-local (LLM-HTTP-specific, not
shared with the scanner/renderer), so it stays in `adapters/llm/`, but
within that boundary there is exactly one error-classification function and
one answer parser, not three.
"""

from __future__ import annotations

import json
import re
import time
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError, field_validator

from tibyan.adapters.llm.prompting import strip_legal_citation_like
from tibyan.adapters.llm.redaction import redact_text
from tibyan.ports.llm import (
    ALLOWED_RELATIONS,
    ExtractedClaimCandidate,
    LLMAuthenticationError,
    LlmExtractClaimsOutcome,
    LLMQuotaExceededError,
    LLMResponseError,
    LlmRunOutcome,
    LLMUnavailableError,
)
from tibyan_schemas.enums import Actions, Conditions, DataCategories, Modality, Polarity

_ALLOWED_POLARITY = frozenset(e.value for e in Polarity)
_ALLOWED_MODALITY = frozenset(e.value for e in Modality)
_ALLOWED_CONDITION_TYPE = frozenset(e.value for e in Conditions)
_ALLOWED_ACTIONS = frozenset(e.value for e in Actions)
_ALLOWED_DATA_CATEGORIES = frozenset(e.value for e in DataCategories)
_MAX_QUOTE_LEN = 4000

DEFAULT_TIMEOUT_SECONDS = 20.0


class LLMDeadlineExceededError(LLMUnavailableError):
    """The caller's own wall-clock stage deadline (`LlmExtractClaimsRequest.
    deadline`) was already in the past before this call could even be
    attempted. Treated as provider-unavailable for `FallbackLLMClient`
    purposes (moves to the next provider / gives up) -- deliberately never
    retried, since retrying cannot un-expire a deadline that has already
    passed.
    """


def remaining_timeout(deadline: float | None, default_timeout: float) -> float:
    """The timeout to actually use for ONE HTTP call: never more than
    `default_timeout` (the provider's own configured timeout), and never
    more than whatever real wall-clock time is left until `deadline` (a
    `time.monotonic()` value). This is what ties a per-provider-call timeout
    to the remaining *stage* budget instead of letting it run however long
    the provider's own fixed timeout allows regardless of how much of the
    stage's 90s is already gone.
    """
    if deadline is None:
        return default_timeout
    remaining = deadline - time.monotonic()
    return max(0.0, min(default_timeout, remaining))


def raise_if_deadline_exceeded(deadline: float | None) -> None:
    """Fail fast -- no network call at all -- when the stage's own deadline
    has already passed. Without this, a provider could still start a brand
    new multi-second call after the budget is already spent, just because
    nothing upstream had checked yet.
    """
    if deadline is not None and deadline - time.monotonic() <= 0:
        raise LLMDeadlineExceededError(
            "extract_claims stage time budget already exhausted before this call"
        )

# Keyword fallback for providers that answer 200 OK with an error *payload*
# (some OpenAI-compatible backends do this for quota) instead of a non-2xx
# status, AND for providers that overload a non-2xx status code the generic
# classification below would otherwise misread — classification must not
# rely on status code alone. Both DeepSeek (HTTP 402 "Insufficient Balance")
# and xAI (HTTP 403 "...used all available credits or reached its monthly
# spending limit") were observed LIVE (B5's own opt-in smoke test, 2026-11-19)
# to answer a billing/quota exhaustion with a status code this module would
# otherwise classify as something else (a generic response error / an auth
# error) — see doc/DECISIONS.md#D-ENG-B5-3. Both are covered below.
_QUOTA_KEYWORDS = re.compile(
    r"(?i)insufficient_quota|insufficient.?balance|quota.?exceed|resource_exhausted|"
    r"rate.?limit|too many requests|out of credits|all available credits|"
    r"spending limit|billing"
)
_UNAVAILABLE_KEYWORDS = re.compile(
    r"(?i)service.?unavailable|server.?error|overloaded|try again later|timeout"
)
# xAI answers a dead/invalid key with HTTP 400 (body:
# `{"code":"invalid-argument","error":"Incorrect API key provided..."}`), not
# 401/403 as the generic per-status rules below assume — observed LIVE
# against the real paid key, B32, 2026-11-28 (see doc/VERIFIED_FACTS.md).
# Checked before the generic status mapping for the same reason
# `_QUOTA_KEYWORDS` is: status code alone is not reliable across providers.
_AUTH_KEYWORDS = re.compile(
    r"(?i)incorrect api key|invalid api key|invalid.?x-api-key|api key not found|"
    r"unauthorized|unauthenticated"
)


def classify_http_error(exc: httpx.HTTPError, response: httpx.Response | None) -> Exception:
    """Map a transport-level failure to one of the closed `LLMProviderError`
    subclasses. Never returns a bare `Exception`/`RuntimeError` — a real
    programming bug elsewhere still propagates as itself, only *expected*
    provider failure shapes are translated here.
    """
    transient = (httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout, httpx.PoolTimeout)
    if isinstance(exc, transient):
        return LLMUnavailableError(redact_text(f"transport error: {type(exc).__name__}"))
    if response is not None:
        return classify_status(response)
    return LLMUnavailableError(redact_text(f"transport error: {type(exc).__name__}: {exc}"))


def classify_status(response: httpx.Response) -> Exception:
    """Classify a completed HTTP response (any status) into the closed set
    of provider-failure exceptions. 2xx responses are never classified as
    errors by status alone — callers must also check the JSON payload for
    the "200 OK but the body says quota exceeded" shape via
    `error_from_payload_keywords`.

    The body's own wording is checked BEFORE the generic per-status rules
    below, not after: a 402 or 403 whose body says the account is out of
    credits/balance/spending limit is quota exhaustion, not a dead key or a
    generic client error, even though the bare status code alone would
    suggest otherwise for at least two real providers (see this module's
    `_QUOTA_KEYWORDS` docstring note for what was actually observed live).
    """
    status = response.status_code
    body_text = redact_text(response.text[:2000])
    if _QUOTA_KEYWORDS.search(response.text):
        return LLMQuotaExceededError(f"HTTP {status} (quota/billing wording in body): {body_text}")
    if _AUTH_KEYWORDS.search(response.text):
        return LLMAuthenticationError(f"HTTP {status} (auth wording in body): {body_text}")
    if status in (429, 402):
        return LLMQuotaExceededError(f"HTTP {status}: {body_text}")
    if status in (401, 403):
        return LLMAuthenticationError(f"HTTP {status}: {body_text}")
    if status in (500, 502, 503, 504):
        return LLMUnavailableError(f"HTTP {status}: {body_text}")
    if 200 <= status < 300:
        # 2xx but caller still wants a classification (e.g. malformed body
        # inside an otherwise-successful response envelope).
        return LLMResponseError(f"HTTP {status} with unparseable body: {body_text}")
    return LLMResponseError(f"HTTP {status}: {body_text}")


def error_from_payload_keywords(payload_text: str) -> Exception | None:
    """Some providers answer 200 OK with an error object in the JSON body
    (quota/outage encoded as data, not as a status code). Returns the
    classified exception, or None if the payload does not look like an
    error at all (the normal case).
    """
    redacted = redact_text(payload_text[:2000])
    if _QUOTA_KEYWORDS.search(payload_text):
        return LLMQuotaExceededError(f"200 OK but payload indicates quota exhaustion: {redacted}")
    if _UNAVAILABLE_KEYWORDS.search(payload_text):
        return LLMUnavailableError(f"200 OK but payload indicates unavailability: {redacted}")
    return None


class _RawAnswer(BaseModel):
    """Pydantic validation (PLAN.md B5: "تحقق Pydantic") of the JSON object
    the model was asked to answer with. Anything that fails this validation
    becomes an `LLMResponseError` — never silently coerced, never passed
    through partially filled.
    """

    relation: str | None = None
    note: str = ""

    @field_validator("relation")
    @classmethod
    def _relation_in_closed_taxonomy(cls, value: str | None) -> str | None:
        if value is not None and value not in ALLOWED_RELATIONS:
            raise ValueError(f"{value!r} is not in the closed MatchRelation taxonomy (I17)")
        return value

    @field_validator("note")
    @classmethod
    def _note_bounded(cls, value: str) -> str:
        return value[:800]


class _RawExtractedClaim(BaseModel):
    """Pydantic validation (B29 Part B1, I17) of ONE model-proposed claim
    object. Any field outside its closed dictionary — or a blank
    `quote_text`/`claim_type` — raises `ValidationError`, which
    `parse_extracted_claims` below catches PER CANDIDATE (one bad item
    never discards the rest of the same model response).
    """

    quote_text: str
    claim_type: str
    polarity: str
    modality: str
    condition_type: str
    actions: list[str] = []
    data_categories: list[str] = []

    @field_validator("quote_text")
    @classmethod
    def _quote_text_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("quote_text must not be blank")
        return value[:_MAX_QUOTE_LEN]

    @field_validator("claim_type")
    @classmethod
    def _claim_type_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("claim_type must not be blank")
        return strip_legal_citation_like(value[:200])

    @field_validator("polarity")
    @classmethod
    def _polarity_closed(cls, value: str) -> str:
        if value not in _ALLOWED_POLARITY:
            raise ValueError(f"{value!r} is not in the closed polarity dictionary (I17)")
        return value

    @field_validator("modality")
    @classmethod
    def _modality_closed(cls, value: str) -> str:
        if value not in _ALLOWED_MODALITY:
            raise ValueError(f"{value!r} is not in the closed modality dictionary (I17)")
        return value

    @field_validator("condition_type")
    @classmethod
    def _condition_type_closed(cls, value: str) -> str:
        if value not in _ALLOWED_CONDITION_TYPE:
            raise ValueError(f"{value!r} is not in the closed condition_type dictionary (I17)")
        return value

    @field_validator("actions")
    @classmethod
    def _actions_closed(cls, values: list[str]) -> list[str]:
        bad = [v for v in values if v not in _ALLOWED_ACTIONS]
        if bad:
            raise ValueError(f"actions contains values outside the closed dictionary (I17): {bad}")
        return values

    @field_validator("data_categories")
    @classmethod
    def _data_categories_closed(cls, values: list[str]) -> list[str]:
        bad = [v for v in values if v not in _ALLOWED_DATA_CATEGORIES]
        if bad:
            raise ValueError(
                f"data_categories contains values outside the closed dictionary (I17): {bad}"
            )
        return values


def parse_extracted_claims(raw_text: str) -> LlmExtractClaimsOutcome:
    """Parse the model's raw text reply (expected to be a JSON array per
    `prompting.build_extraction_prompt`'s own instructions) into validated
    `ExtractedClaimCandidate`s. Tolerates a code-fence-wrapped array (same
    real-world quirk `parse_model_answer` already tolerates). A response
    that is not even a JSON array at all is an `LLMResponseError` (the
    provider failed to answer in the agreed shape); an individual array
    element that fails `_RawExtractedClaim` validation is silently counted
    in `rejected_count` and excluded from `candidates` — never raises for
    the whole batch, and never partially/coerced into `candidates`.
    """
    text = raw_text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
        text = text.strip()
    try:
        data: Any = json.loads(text)
    except json.JSONDecodeError as exc:
        raise LLMResponseError(
            redact_text(f"model answer was not valid JSON: {exc}; text={text[:500]!r}")
        ) from exc
    if not isinstance(data, list):
        raise LLMResponseError(
            f"model extraction answer JSON was not an array: {type(data).__name__}"
        )

    candidates: list[ExtractedClaimCandidate] = []
    rejected_count = 0
    for item in data:
        if not isinstance(item, dict):
            rejected_count += 1
            continue
        try:
            raw = _RawExtractedClaim.model_validate(item)
        except ValidationError:
            rejected_count += 1
            continue
        candidates.append(
            ExtractedClaimCandidate(
                quote_text=raw.quote_text,
                claim_type=raw.claim_type,
                polarity=raw.polarity,
                modality=raw.modality,
                condition_type=raw.condition_type,
                actions=tuple(raw.actions),
                data_categories=tuple(raw.data_categories),
            )
        )
    return LlmExtractClaimsOutcome(candidates=tuple(candidates), rejected_count=rejected_count)


def parse_model_answer(raw_text: str) -> LlmRunOutcome:
    """Parse the model's raw text reply (expected to be a small JSON object
    per `prompting.build_prompt`'s instructions) into a validated
    `LlmRunOutcome`. Tolerates a model that wraps the JSON in a code fence
    (```json ... ```) — a common real-world quirk — but otherwise requires a
    well-formed `{"relation": ..., "note": ...}` object; anything else is an
    `LLMResponseError`, which the fallback chain treats as that provider
    having failed (a provider that cannot answer in the agreed shape is as
    useless as one that is down).
    """
    text = raw_text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
        text = text.strip()
    try:
        data: Any = json.loads(text)
    except json.JSONDecodeError as exc:
        raise LLMResponseError(
            redact_text(f"model answer was not valid JSON: {exc}; text={text[:500]!r}")
        ) from exc
    if not isinstance(data, dict):
        raise LLMResponseError(f"model answer JSON was not an object: {type(data).__name__}")
    try:
        answer = _RawAnswer.model_validate(data)
    except ValidationError as exc:
        raise LLMResponseError(redact_text(f"model answer failed validation: {exc}")) from exc
    return LlmRunOutcome(relation=answer.relation, note=strip_legal_citation_like(answer.note))


__all__ = [
    "DEFAULT_TIMEOUT_SECONDS",
    "LLMDeadlineExceededError",
    "classify_http_error",
    "classify_status",
    "error_from_payload_keywords",
    "parse_extracted_claims",
    "parse_model_answer",
    "raise_if_deadline_exceeded",
    "remaining_timeout",
]
