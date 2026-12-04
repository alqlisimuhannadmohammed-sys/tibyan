"""REPORT-REWRITE: a short, best-effort Arabic gloss of an English policy
quote, for PRESENTATION ONLY — never part of the evidence (I2: the stored
`quote_text`/rendered verbatim quote is never altered by this module; the
gloss is purely an extra, clearly-labeled explanatory line next to it).

Deliberately NOT routed through `tibyan.adapters.llm.fallback.
FallbackLLMClient`/the gate's own provider chain: this is a presentation
concern with its own much lower stakes (a wrong gloss only confuses a
reader for one line of explanatory text; it can never raise/lower a
verdict), so it stays a single direct, best-effort HTTP call — any failure
(network, missing key, timeout, malformed response) returns `None`
immediately, never raises, never blocks report generation.

Caching: `functools.lru_cache` keyed on the exact quote text, for this
process's lifetime only — not persisted across restarts or shared between
worker/API processes. A real persistent cache (e.g. a `core.*` table) would
need a migration, which is out of this phase's explicit "no new backend
features" scope; this in-process cache still avoids re-requesting the same
quote's gloss on every PDF regeneration within one running process.
"""

from __future__ import annotations

import os
from functools import lru_cache

import httpx

_GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
_XAI_API_URL = "https://api.x.ai/v1/responses"
_TIMEOUT_SECONDS = 8.0
_MAX_QUOTE_CHARS = 600  # a gloss is only ever useful for a short quote anyway
# STABILIZE item 5: a real truncation was observed on a live wikipedia.org
# PDF at the old limit (200) -- raised well past what one short Arabic
# explanatory sentence needs. Still bounded (never unbounded generation);
# a genuine `finish_reason == "length"`/incomplete response past even this
# is discarded outright (see `_request_gloss_groq`/`_request_gloss_xai`),
# never shown mid-sentence.
_MAX_GLOSS_TOKENS = 400

_GLOSS_PROMPT_AR = (
    "ترجم المقتبس الإنجليزي التالي إلى جملة عربية قصيرة واحدة "
    "توضيحية فقط (لا تضف ولا تحذف معنى، لا تُصدر رأياً). أجب "
    "بالجملة العربية فقط، بلا مقدمات."
)


def _request_gloss_groq(quote_text: str) -> str | None:
    """Returns the real gloss, `None` for any non-quota failure (never
    raises), or re-raises `httpx.HTTPStatusError` specifically for HTTP 429
    (quota/rate-limit exhausted) so the caller below can fall through to
    the next provider instead of this one case silently giving up."""
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        return None
    response = httpx.post(
        _GROQ_API_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b"),
            "messages": [
                {"role": "system", "content": _GLOSS_PROMPT_AR},
                {"role": "user", "content": quote_text[:_MAX_QUOTE_CHARS]},
            ],
            "temperature": 0.0,
            "max_tokens": _MAX_GLOSS_TOKENS,
        },
        timeout=_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    choice = response.json()["choices"][0]
    # STABILIZE item 5: a real truncated gloss (cut off mid-sentence
    # because `max_tokens` was hit, `finish_reason == "length"`) is worse
    # than no gloss at all — this is presentation-only explanatory text,
    # and a sentence that stops mid-word reads as broken, not helpful.
    # Discarded here rather than shown; raising `_MAX_GLOSS_TOKENS` well
    # past what one short Arabic sentence needs (found live: 200 was
    # occasionally too tight) makes this the rare exception, not the norm.
    if choice.get("finish_reason") == "length":
        return None
    content = choice["message"]["content"]
    gloss = str(content).strip()
    return gloss or None


def _request_gloss_xai(quote_text: str) -> str | None:
    """Follow-up (MY-AUDITS final-polish, Part C item 6): the real next
    provider in this project's own `Gemini -> DeepSeek -> Grok/xAI` chain
    (CLAUDE.md) — tried only when Groq itself reports quota exhaustion
    (HTTP 429), never as a first choice, and still strictly presentation-
    only/best-effort: any failure here returns `None` exactly like Groq's
    own catch-all below, it never blocks report generation."""
    api_key = os.environ.get("XAI_API_KEY")
    if not api_key:
        return None
    response = httpx.post(
        _XAI_API_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": os.environ.get("GROK_MODEL_DEFAULT", "grok-4.5"),
            "input": f"{_GLOSS_PROMPT_AR}\n\n{quote_text[:_MAX_QUOTE_CHARS]}",
            "max_output_tokens": _MAX_GLOSS_TOKENS,
        },
        timeout=_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    body = response.json()
    # STABILIZE item 5: the Responses-API shape's own truncation marker
    # (`status: "incomplete"`, `incomplete_details.reason: "max_output_
    # tokens"`) — discarded the same way as Groq's `finish_reason ==
    # "length"` above, never shown as a cut-off sentence.
    if body.get("status") == "incomplete":
        return None
    # xAI's `/v1/responses` shape (confirmed live, B32 — `grok.py`'s own
    # docstring): reply text at `output[].content[].text`, no top-level
    # `output_text` field.
    for item in body.get("output", []):
        for part in item.get("content", []):
            text = part.get("text")
            if text:
                return str(text).strip() or None
    return None


def _request_gloss(quote_text: str) -> str | None:
    try:
        return _request_gloss_groq(quote_text)
    except httpx.HTTPStatusError as err:
        if err.response.status_code != 429:
            return None
        try:
            return _request_gloss_xai(quote_text)
        except Exception:  # noqa: BLE001 - presentation-only, must never block the report
            return None
    except Exception:  # noqa: BLE001 - presentation-only, must never block the report
        return None


@lru_cache(maxsize=512)
def gloss_quote(quote_text: str) -> str | None:
    """Best-effort short Arabic gloss of `quote_text`, or `None` if
    unavailable for any reason. Cached per exact quote text for this
    process's lifetime (see module docstring). On Groq quota exhaustion
    (HTTP 429), retried once through xAI/Grok — the next real provider in
    this project's own fallback chain — before giving up."""
    if not quote_text or not quote_text.strip():
        return None
    return _request_gloss(quote_text)


def clear_gloss_cache_for_tests() -> None:
    gloss_quote.cache_clear()


__all__ = ["gloss_quote", "clear_gloss_cache_for_tests"]
