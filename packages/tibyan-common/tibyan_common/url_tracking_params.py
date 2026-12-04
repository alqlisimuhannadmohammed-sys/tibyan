"""VERDICT-POWER-3 item 3: strip known tracking query parameters from a
target/policy URL before it is stored, displayed, or used for idempotency —
`utm_source=...&fbclid=...` on an otherwise-identical URL should not be
treated as a different audit target, and should not clutter the displayed
URL. Pure string logic (stdlib `urllib.parse` only), no I/O.

Only a closed, explicit list of known tracking parameters is removed; every
other query parameter (including ones this project does not recognize) is
kept untouched — never a guess at what "looks like tracking". Fragments and
the path are never touched.
"""

from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

_TRACKING_PARAM_PREFIXES: tuple[str, ...] = ("utm_",)
_TRACKING_PARAM_NAMES: frozenset[str] = frozenset(
    {"fbclid", "gclid", "mc_cid", "mc_eid", "ref_src"}
)


def _is_tracking_param(name: str) -> bool:
    lowered = name.lower()
    return lowered in _TRACKING_PARAM_NAMES or any(
        lowered.startswith(prefix) for prefix in _TRACKING_PARAM_PREFIXES
    )


def strip_tracking_params(url: str) -> str:
    """Returns `url` with every known tracking query parameter removed,
    keeping every other query parameter, the path, and the fragment
    unchanged. Returns `url` unchanged if it has no query string at all, or
    if parsing fails for any reason (never raises — this is a display/
    idempotency convenience, not a validator)."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return url
    if not parts.query:
        return url
    kept_params = [
        (name, value) for name, value in parse_qsl(parts.query, keep_blank_values=True)
        if not _is_tracking_param(name)
    ]
    new_query = urlencode(kept_params)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, new_query, parts.fragment))


__all__ = ["strip_tracking_params"]
