"""Groq adapter -- `LLMProvider` over Groq's OpenAI-compatible chat
completions endpoint (`POST https://api.groq.com/openai/v1/chat/completions`,
https://console.groq.com/docs/api-reference#chat-create). Verified LIVE
2026-11-27 (Part G): `GET /openai/v1/models` with the real `.env.local` key
returns 200 with a real model list; a real chat-completions call with
`response_format: {"type": "json_object"}` also returns 200 with the reply
text at the same `choices[0].message.content` path DeepSeek/Gemini already
use (plus one extra field, `choices[0].message.reasoning`, which this
adapter never reads -- some Groq-hosted models, including the default below,
are reasoning models that put their chain-of-thought there and keep
`content` to just the final answer). Full verification notes + the chosen
model's id/source/date: `doc/VERIFIED_FACTS.md`.

**Not xAI/Grok** (`tibyan.adapters.llm.grok.GrokProvider`, a different
company, a different API, a different key -- `XAI_API_KEY`). Groq is a
separate inference-hosting company; its key prefix is `gsk_`, never reused
from or confused with `xai-...` keys (`tibyan.adapters.llm.redaction`'s
`_KEY_SHAPE_PATTERNS` has a dedicated pattern for each).
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import httpx

from tibyan.adapters.llm.base import (
    DEFAULT_TIMEOUT_SECONDS,
    classify_http_error,
    classify_status,
    error_from_payload_keywords,
    parse_extracted_claims,
    parse_model_answer,
    raise_if_deadline_exceeded,
    remaining_timeout,
)
from tibyan.adapters.llm.prompting import build_extraction_prompt, build_prompt
from tibyan.ports.llm import (
    LlmExtractClaimsOutcome,
    LlmExtractClaimsRequest,
    LlmMatchRequest,
    LLMResponseError,
    LlmRunOutcome,
)

# Verified live 2026-11-27 (doc/VERIFIED_FACTS.md): a general-purpose
# reasoning model with real Arabic ability (confirmed with a live Arabic
# prompt/response above) and real JSON-object response-format support --
# the other 10 models this account's key can see are a speech-to-text pair
# (whisper-*), a TTS pair (canopylabs/orpheus-*), two small prompt-guard
# classifiers, and an Arabic-specialized 7B model (allam-2-7b) too small
# for this task's structured-extraction accuracy bar.
DEFAULT_MODEL = "openai/gpt-oss-120b"
API_URL = "https://api.groq.com/openai/v1/chat/completions"

# Groq's documented rate-limit response is a plain HTTP 429 with a
# `Retry-After` header (seconds) -- honored exactly when present; a bounded
# exponential backoff (1s, 2s, 4s) is the fallback when the header is
# missing or unparseable. 3 total attempts per call (1 initial + 2 retries)
# keeps one segment's rate-limit backoff from stalling the whole
# `run_extract_claims` 40-segment loop for too long; `FallbackLLMClient`'s
# own un-tuned `retries_per_provider` (only applied to `LLMUnavailableError`
# -- CLAUDE.md "no caller changes") is unaffected and untouched by this.
_MAX_RATE_LIMIT_ATTEMPTS = 3
_BACKOFF_SECONDS = (1.0, 2.0, 4.0)


# A real bug found live (B35b/EVAL-1 follow-up): Groq's own `retry-after`
# header can legitimately name several hundred seconds (observed directly:
# `x-ratelimit-reset-requests: 15m50.4s` under this account's real
# request-budget reset) -- sleeping for the header's raw value with no cap
# meant one real 429 could block this call, synchronously, for minutes,
# which is exactly what made a real live run take tens of minutes instead
# of under a minute. Capped so a provider that is genuinely rate-limited
# falls through to the next provider in the real chain quickly instead of
# hanging the whole demo waiting on it.
_MAX_RETRY_AFTER_WAIT_SECONDS = 20.0


def _retry_after_seconds(response: httpx.Response) -> float | None:
    raw = response.headers.get("retry-after")
    if raw is None:
        return None
    try:
        return max(0.0, min(float(raw), _MAX_RETRY_AFTER_WAIT_SECONDS))
    except ValueError:
        return None


class GroqProvider:
    name = "groq"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = DEFAULT_MODEL,
        client: httpx.Client | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout = timeout
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=timeout)
        # Test-injectable (never a real sleep in a unit test) -- same
        # pattern as every other adapter's `client=` seam.
        self._sleep = sleep

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def _post_with_rate_limit_retry(
        self, body: dict[str, Any], deadline: float | None
    ) -> httpx.Response:
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        last_response: httpx.Response | None = None
        for attempt in range(_MAX_RATE_LIMIT_ATTEMPTS):
            raise_if_deadline_exceeded(deadline)
            call_timeout = remaining_timeout(deadline, self._timeout)
            try:
                response = self._client.post(
                    API_URL, json=body, headers=headers, timeout=call_timeout
                )
            except httpx.HTTPError as exc:
                raise classify_http_error(exc, None) from exc
            if response.status_code != 429:
                return response
            last_response = response
            if attempt == _MAX_RATE_LIMIT_ATTEMPTS - 1:
                break
            wait = _retry_after_seconds(response)
            if wait is None:
                wait = _BACKOFF_SECONDS[min(attempt, len(_BACKOFF_SECONDS) - 1)]
            # Never sleep past the stage's own remaining budget (the real
            # bug: an uncapped Retry-After/backoff sleep used to be able to
            # run well past EXTRACTION_TIME_BUDGET_SECONDS on its own,
            # because nothing tied this wait to the caller's deadline).
            if deadline is not None:
                wait = max(0.0, min(wait, deadline - time.monotonic()))
                if wait <= 0:
                    raise_if_deadline_exceeded(deadline)
            self._sleep(wait)
        assert last_response is not None
        return last_response

    def run(self, request: LlmMatchRequest) -> LlmRunOutcome:
        body = {
            "model": self._model,
            "messages": [{"role": "user", "content": build_prompt(request)}],
            "response_format": {"type": "json_object"},
        }
        response = self._post_with_rate_limit_retry(body, None)

        if response.status_code >= 400:
            raise classify_status(response)

        payload_error = error_from_payload_keywords(response.text)
        if payload_error is not None:
            raise payload_error

        try:
            data = response.json()
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMResponseError(f"unexpected Groq response shape: {exc}") from exc

        return parse_model_answer(text)

    def extract_claims(self, request: LlmExtractClaimsRequest) -> LlmExtractClaimsOutcome:
        # No `response_format: json_object` here (same reasoning as
        # DeepSeekProvider's own extract_claims): the extraction answer is a
        # JSON ARRAY, which that OpenAI-compatible strict mode rejects.
        body = {
            "model": self._model,
            "messages": [{"role": "user", "content": build_extraction_prompt(request)}],
        }
        response = self._post_with_rate_limit_retry(body, request.deadline)

        if response.status_code >= 400:
            raise classify_status(response)

        payload_error = error_from_payload_keywords(response.text)
        if payload_error is not None:
            raise payload_error

        try:
            data = response.json()
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMResponseError(f"unexpected Groq response shape: {exc}") from exc

        return parse_extracted_claims(text)


__all__ = ["DEFAULT_MODEL", "GroqProvider"]
