"""B29 Part A2: deterministic ar/en language detection for a fetched policy
document's `text_original`, by literal character-ratio — no third-party
language-ID library, no model call, no heuristic beyond counting codepoints
in the Arabic Unicode blocks vs. ASCII Latin letters. Closed output
vocabulary matches `evid.documents.lang`'s own CHECK list
(`apps/api/migrations/sql/0003_evid.sql`): `'ar'|'en'|'mixed'|'other'`.
"""

from __future__ import annotations

_ARABIC_RANGES: tuple[tuple[int, int], ...] = (
    (0x0600, 0x06FF),  # Arabic
    (0x0750, 0x077F),  # Arabic Supplement
    (0x08A0, 0x08FF),  # Arabic Extended-A
    (0xFB50, 0xFDFF),  # Arabic Presentation Forms-A
    (0xFE70, 0xFEFF),  # Arabic Presentation Forms-B
)


def _is_arabic_letter(ch: str) -> bool:
    code = ord(ch)
    return any(lo <= code <= hi for lo, hi in _ARABIC_RANGES)


def _is_latin_letter(ch: str) -> bool:
    return ("a" <= ch <= "z") or ("A" <= ch <= "Z")


def detect_language(text: str) -> str:
    """`'ar'`/`'en'` when one script's letters make up at least 70% of all
    Arabic+Latin letters found; `'mixed'` when both are substantially
    present; `'other'` when neither script has any letters at all (e.g. a
    document in a third script, or no alphabetic content whatsoever).
    Whitespace/digits/punctuation never count toward either total, so a
    document that is mostly numbers/markup is judged purely on whatever
    actual letters remain.
    """
    arabic_count = 0
    latin_count = 0
    for ch in text:
        if _is_arabic_letter(ch):
            arabic_count += 1
        elif _is_latin_letter(ch):
            latin_count += 1
    total = arabic_count + latin_count
    if total == 0:
        return "other"
    arabic_ratio = arabic_count / total
    if arabic_ratio >= 0.7:
        return "ar"
    if arabic_ratio <= 0.3:
        return "en"
    return "mixed"


__all__ = ["detect_language"]
