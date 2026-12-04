"""Grok/xAI adapter — `LLMProvider` over xAI's `/v1/responses` endpoint, the
exact shape given in `tools.txt.txt`'s own curl example and confirmed
against https://docs.x.ai/docs/api-reference (checked live 2026-11-19):
`POST https://api.x.ai/v1/responses` with `{"model": ..., "input": ...}`,
bearer auth, reply text at `output[].content[].text` (there is no top-level
`output_text` field in the current API).

B32 (2026-11-28, paid key): re-verified live against the real, now-paid
`XAI_API_KEY`. `GET /v1/models` returns exactly `grok-4.3`, `grok-4.5`,
`grok-imagine-image` — `grok-4.7` (the previous default) does not exist on
this account and a request naming it would 404/400. `grok-4.5` answered a
real Arabic JSON-extraction prompt correctly over this same `/v1/responses`
shape (see `doc/VERIFIED_FACTS.md`'s B32 section), so it is now
`DEFAULT_MODEL`. Also found live: an invalid key gets HTTP **400**
(`{"code":"invalid-argument","error":"Incorrect API key provided..."}`), not
401/403 as this module previously assumed — `classify_status` now checks
the body wording for this case before falling through to the generic
per-status rules (see `_AUTH_KEYWORDS` in `base.py`).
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

# Matches the `.env.example` key name reserved for this since B0
# (`GROK_MODEL_DEFAULT`) — this module's own default mirrors it so a bare
# `GrokProvider()` and the `.env`-driven config path agree.
DEFAULT_MODEL = "grok-4.5"
API_URL = "https://api.x.ai/v1/responses"

# xAI's own observed latency runs higher than the other providers (B32 live
# runs), so its HTTP request timeout is raised to 60s here -- this is the
# per-request timeout only, NOT the Retry-After wait-sleep cap (that 20s cap
# is separate, in the worker's retry/backoff path, and stays untouched).
GROK_REQUEST_TIMEOUT_SECONDS = 60.0


class GrokProvider:
    name = "grok"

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
        body = {"model": self._model, "input": build_prompt(request)}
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
            text = _extract_output_text(data)
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMResponseError(f"unexpected xAI response shape: {exc}") from exc

        return parse_model_answer(text)

    def extract_claims(self, request: LlmExtractClaimsRequest) -> LlmExtractClaimsOutcome:
        raise_if_deadline_exceeded(request.deadline)
        call_timeout = remaining_timeout(request.deadline, self._timeout)
        body = {"model": self._model, "input": build_extraction_prompt(request)}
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
            text = _extract_output_text(data)
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMResponseError(f"unexpected xAI response shape: {exc}") from exc

        return parse_extracted_claims(text)


def _extract_output_text(data: dict[str, object]) -> str:
    output = data["output"]
    assert isinstance(output, list)
    for item in output:
        assert isinstance(item, dict)
        for content in item.get("content", []):
            assert isinstance(content, dict)
            text = content.get("text")
            if content.get("type") == "output_text" and isinstance(text, str):
                return text
    raise KeyError("no output_text content item found in xAI response.output")


__all__ = ["DEFAULT_MODEL", "GrokProvider"]
