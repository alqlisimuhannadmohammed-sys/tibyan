"""Redaction-safe logging for every LLM adapter (CLAUDE.md: never log/print
a real API key; I7's "no raw cookie/token values, fingerprint+length only"
discipline applied here to LLM credentials instead of browser cookies).

This is not "omit the key by convention" — every function here actively
scans the text it is given and replaces anything that looks like a secret,
so a caller that *accidentally* tries to log a raw `Authorization` header or
a key value still can't get it through. `test_redaction.py` proves this by
constructing a deliberately-leaking log line and asserting the key substring
never survives.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

_BEARER_RE = re.compile(r"(?i)\bBearer\s+([A-Za-z0-9._\-]{8,})")
_AUTH_HEADER_RE = re.compile(r"(?i)(authorization\s*[:=]\s*)([^\s,;]+)")
_X_GOOG_KEY_RE = re.compile(r"(?i)(x-goog-api-key\s*[:=]\s*)([^\s,;]+)")

# Known provider key *shapes*, so a key value typed directly into free text
# (not behind a "Bearer "/"Authorization:" marker at all) is still caught —
# this is what makes redaction a real scan, not a header-name convention.
_KEY_SHAPE_PATTERNS = (
    re.compile(r"\bAQ\.[A-Za-z0-9_-]{20,}\b"),  # Gemini AI Studio key shape
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),  # DeepSeek (OpenAI-style) key shape
    re.compile(r"\bxai-[A-Za-z0-9]{20,}\b"),  # xAI key shape
    re.compile(r"\bgsk_[A-Za-z0-9]{20,}\b"),  # Groq key shape (Part G)
)

REDACTED = "[REDACTED]"


def redact_secret_value(value: str) -> str:
    """Fully redact a value known to BE a secret (not scan free text)."""
    if not value:
        return value
    return REDACTED


def redact_text(text: str) -> str:
    """Scan arbitrary text (a log line, an exception message, a prompt we
    are about to log) and strip anything that looks like a bearer token, an
    Authorization/x-goog-api-key header value, or a known provider key
    shape. Safe to call on text that contains no secret at all (no-op).
    """
    out = _BEARER_RE.sub(f"Bearer {REDACTED}", text)
    out = _AUTH_HEADER_RE.sub(lambda m: f"{m.group(1)}{REDACTED}", out)
    out = _X_GOOG_KEY_RE.sub(lambda m: f"{m.group(1)}{REDACTED}", out)
    for pattern in _KEY_SHAPE_PATTERNS:
        out = pattern.sub(REDACTED, out)
    return out


def redact_headers(headers: Mapping[str, str]) -> dict[str, str]:
    """Redact an HTTP headers mapping before it is ever logged. Every
    header whose name case-insensitively matches a known credential carrier
    is replaced, regardless of its value's shape (belt + suspenders with
    `redact_text`, which also catches secrets that leak into non-header
    fields such as a query string or an error message).
    """
    sensitive = {"authorization", "x-goog-api-key", "x-api-key", "api-key"}
    return {k: (REDACTED if k.lower() in sensitive else v) for k, v in headers.items()}


def safe_log_line(message: str, *, headers: Mapping[str, str] | None = None) -> str:
    """Build one redaction-safe log line: headers are redacted by name,
    then the whole composed line is *also* scanned by `redact_text` so a
    secret that leaked into `message` itself (e.g. an adapter that
    accidentally interpolated the raw key into an error string) is still
    caught. This double pass is the "actually tested, not just omitted by
    convention" guarantee CLAUDE.md/B5 asks for.
    """
    line = message
    if headers is not None:
        redacted_headers = redact_headers(headers)
        line = f"{message} headers={redacted_headers}"
    return redact_text(line)


__all__ = [
    "REDACTED",
    "redact_headers",
    "redact_secret_value",
    "redact_text",
    "safe_log_line",
]
