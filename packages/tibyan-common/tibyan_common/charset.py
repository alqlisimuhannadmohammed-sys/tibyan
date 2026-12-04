"""Closed charset classification for `evid.value_observations.charset_class`.

The six values below are the literal `CHECK (charset_class IN (...))` list
in `apps/api/migrations/sql/0003_evid.sql` (closing `doc/OPEN_QUESTIONS.md
#11`, Analysis 4 §4.5.1's own B2 gap note) and `packages/schemas/src/schema/
taxonomy/charset-class.schema.json` — a closed vocabulary (I17), so this
module raises rather than inventing a seventh value no caller declared.
"""

from __future__ import annotations

import re

CHARSET_CLASSES: tuple[str, ...] = ("digits", "hex", "base64url", "alnum", "mixed", "other")

_DIGITS_RE = re.compile(r"^[0-9]+$")
_HEX_RE = re.compile(r"^[0-9a-fA-F]+$")
_BASE64URL_RE = re.compile(r"^[A-Za-z0-9_-]+={0,2}$")
_ALNUM_RE = re.compile(r"^[A-Za-z0-9]+$")
_MIXED_RE = re.compile(r"^[A-Za-z0-9+/=_.~:-]+$")


def classify_charset(value: bytes) -> str:
    """Classify `value` into exactly one of `CHARSET_CLASSES`.

    Order matters (most specific first): a run of only digits is `digits`
    before it is considered `hex`; a run of only hex digits is `hex` before
    the broader `alnum`; `base64url` only matches once letters beyond [a-f]
    or `-`/`_`/`=` padding appear (otherwise it would always shadow `hex`).
    Anything with printable-but-non-alnum punctuation beyond the base64url
    alphabet is `mixed`; anything else (non-ASCII, binary, empty) is
    `other`.
    """
    if not value:
        return "other"
    try:
        text = value.decode("ascii")
    except UnicodeDecodeError:
        return "other"

    if _DIGITS_RE.match(text):
        return "digits"
    if _HEX_RE.match(text):
        return "hex"
    if _ALNUM_RE.match(text):
        return "alnum"
    if _BASE64URL_RE.match(text) and any(c not in "0123456789abcdefABCDEF" for c in text):
        return "base64url"
    if _MIXED_RE.match(text):
        return "mixed"
    return "other"


__all__ = ["CHARSET_CLASSES", "classify_charset"]
