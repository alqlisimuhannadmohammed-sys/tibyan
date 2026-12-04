"""URL path redaction — the shared primitive behind
`evid.events.path_redacted` (`apps/api/migrations/sql/0003_evid.sql`).

The query string itself is never kept (its *parameter names only* are
captured separately in `query_param_names text[]` by the caller — this
module only ever sees/returns the path). Within the path, any segment that
looks like an opaque identifier (long, high-entropy-looking token — the
kind of thing that shows up in REST paths like `/users/3f9a.../profile` or
a session id baked into the path) is replaced with a fixed placeholder, so
a redacted path is safe to store and compare across sessions without ever
carrying a real identifier value. Named explicitly in CLAUDE.md as one of
the functions requiring a single shared implementation ("تنقيح المسار").
"""

from __future__ import annotations

import re

_PLACEHOLDER = "{id}"

# A segment is treated as an opaque identifier if it is long enough AND
# composed of a charset consistent with an encoded token (hex, base64url,
# digits, or UUID-with-dashes) — plain words ("profile", "privacy-policy")
# are always kept verbatim so the redacted path stays legible.
_UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
_TOKEN_CHARSET_RE = re.compile(r"^[A-Za-z0-9_-]+$")
_MIN_OPAQUE_LENGTH = 16


def _looks_opaque(segment: str) -> bool:
    if _UUID_RE.match(segment):
        return True
    if len(segment) < _MIN_OPAQUE_LENGTH:
        return False
    if not _TOKEN_CHARSET_RE.match(segment):
        return False
    # Require at least one digit AND one letter (or pure digits) — a long
    # all-lowercase English word ("privacy-policy-and-cookie-notice") is
    # still not an opaque token even past the length threshold.
    has_digit = any(c.isdigit() for c in segment)
    has_alpha = any(c.isalpha() for c in segment)
    return has_digit or not has_alpha or (has_digit and has_alpha and "-" not in segment)


def redact_path(raw_path: str) -> str:
    """Return `raw_path` (no query string, no fragment — strip those first)
    with every opaque-looking segment replaced by `{id}`.

    Idempotent: redacting an already-redacted path returns it unchanged.
    """
    path = raw_path.split("?", 1)[0].split("#", 1)[0]
    if not path:
        return path
    leading_slash = path.startswith("/")
    segments = [s for s in path.split("/") if s != ""]
    redacted = [_PLACEHOLDER if _looks_opaque(s) else s for s in segments]
    rebuilt = "/".join(redacted)
    return f"/{rebuilt}" if leading_slash else rebuilt


__all__ = ["redact_path"]
