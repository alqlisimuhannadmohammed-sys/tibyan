"""DeepSeek adapter — `LLMProvider` over DeepSeek's OpenAI-compatible chat
completions endpoint (`POST https://api.deepseek.com/chat/completions`,
https://api-docs.deepseek.com/api/create-chat-completion, checked live
2026-11-19: current model names are `deepseek-flash` and `deepseek-v4-pro`;
the legacy `deepseek-chat`/`deepseek-v4-flash` names are still accepted but
retired/aliased server-side, so this adapter defaults to the current name).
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

DEFAULT_MODEL = "deepseek-flash"
API_URL = "https://api.deepseek.com/chat/completions"


class DeepSeekProvider:
    name = "deepseek"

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
        body = {
            "model": self._model,
            "messages": [{"role": "user", "content": build_prompt(request)}],
            "response_format": {"type": "json_object"},
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        try:
            response = self._client.post(API_URL, json=body, headers=headers)
        except httpx.HTTPError as exc:
            raise classify_http_error(exc, None) from exc

        if response.status_code >= 400:
            raise classify_status(response)

        payload_error = error_from_payload_keywords(response.text)
        if payload_error is not None:
            raise payload_error

        try:
            data = response.json()
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMResponseError(f"unexpected DeepSeek response shape: {exc}") from exc

        return parse_model_answer(text)

    def extract_claims(self, request: LlmExtractClaimsRequest) -> LlmExtractClaimsOutcome:
        # No `response_format: json_object` here (unlike `run()` above): the
        # extraction answer is a JSON ARRAY, which that OpenAI-compatible
        # strict mode rejects — the prompt's own explicit "output ONLY the
        # JSON array" instruction plus `parse_extracted_claims`'s
        # code-fence tolerance carry the same guarantee without it.
        raise_if_deadline_exceeded(request.deadline)
        call_timeout = remaining_timeout(request.deadline, self._timeout)
        body = {
            "model": self._model,
            "messages": [{"role": "user", "content": build_extraction_prompt(request)}],
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        try:
            response = self._client.post(API_URL, json=body, headers=headers, timeout=call_timeout)
        except httpx.HTTPError as exc:
            raise classify_http_error(exc, None) from exc

        if response.status_code >= 400:
            raise classify_status(response)

        payload_error = error_from_payload_keywords(response.text)
        if payload_error is not None:
            raise payload_error

        try:
            data = response.json()
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMResponseError(f"unexpected DeepSeek response shape: {exc}") from exc

        return parse_extracted_claims(text)


__all__ = ["DEFAULT_MODEL", "DeepSeekProvider"]
