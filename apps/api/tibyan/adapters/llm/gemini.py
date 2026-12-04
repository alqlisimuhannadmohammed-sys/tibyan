"""Gemini adapter — `LLMProvider` over Google's current REST
`generateContent` endpoint (`v1beta/models/{model}:generateContent`,
https://ai.google.dev/api/generate-content, checked live 2026-11-19).

Auth is sent as the `x-goog-api-key` header (not the older `?key=` query
parameter) specifically so the key never appears in a URL that might get
logged by an HTTP client/proxy — consistent with this project's "never log
a raw secret" rule, one layer earlier than `redaction.py` even has to act.
"""

from __future__ import annotations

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

# "gemini-flash-latest" is a Google-maintained alias that always points at
# the current fast/cheap Flash model — chosen as the default specifically so
# this adapter does not hardcode a dated model name that model deprecation
# would silently break (overridable via GEMINI_MODEL for a pinned model).
DEFAULT_MODEL = "gemini-flash-latest"
API_BASE = "https://generativelanguage.googleapis.com/v1beta"


class GeminiProvider:
    name = "gemini"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = DEFAULT_MODEL,
        client: httpx.Client | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout = timeout
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=timeout)

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def run(self, request: LlmMatchRequest) -> LlmRunOutcome:
        url = f"{API_BASE}/models/{self._model}:generateContent"
        body = {
            "contents": [{"role": "user", "parts": [{"text": build_prompt(request)}]}],
            "generationConfig": {"responseMimeType": "application/json"},
        }
        headers = {"x-goog-api-key": self._api_key, "Content-Type": "application/json"}
        try:
            response = self._client.post(url, json=body, headers=headers)
        except httpx.HTTPError as exc:
            raise classify_http_error(exc, None) from exc

        if response.status_code >= 400:
            raise classify_status(response)

        payload_error = error_from_payload_keywords(response.text)
        if payload_error is not None:
            raise payload_error

        try:
            data = response.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMResponseError(f"unexpected Gemini response shape: {exc}") from exc

        return parse_model_answer(text)

    def extract_claims(self, request: LlmExtractClaimsRequest) -> LlmExtractClaimsOutcome:
        raise_if_deadline_exceeded(request.deadline)
        call_timeout = remaining_timeout(request.deadline, self._timeout)
        url = f"{API_BASE}/models/{self._model}:generateContent"
        body = {
            "contents": [{"role": "user", "parts": [{"text": build_extraction_prompt(request)}]}],
            "generationConfig": {"responseMimeType": "application/json"},
        }
        headers = {"x-goog-api-key": self._api_key, "Content-Type": "application/json"}
        try:
            response = self._client.post(url, json=body, headers=headers, timeout=call_timeout)
        except httpx.HTTPError as exc:
            raise classify_http_error(exc, None) from exc

        if response.status_code >= 400:
            raise classify_status(response)

        payload_error = error_from_payload_keywords(response.text)
        if payload_error is not None:
            raise payload_error

        try:
            data = response.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMResponseError(f"unexpected Gemini response shape: {exc}") from exc

        return parse_extracted_claims(text)


__all__ = ["DEFAULT_MODEL", "GeminiProvider"]
