"""Arabic text normalization for matching only (POL-05), per
Analysis/Detailed Analysis 2.txt §3.10.1 (steps N1-N7) and the offset-map
requirement repeated in Analysis/Detailed Analysis 3.txt §4.5.1 ب/ج:

    "كل خطوة تحتفظ بخريطة إزاحة ترجع كل موضع في النص المطبّع إلى موضعه في
    الأصل، والاقتباس المعروض يؤخذ دائماً من الأصل (POL-05)."

Pure, dependency-free (stdlib `unicodedata`/`re` only). No I/O, no framework
import — satisfies the `domain-is-pure` import-linter contract.

Design decision (doc/DECISIONS.md#D-ENG-B4-1): NFKC is applied PER CODE POINT,
not on the whole string at once. Analysis 4 §5.3ب fixes the offset unit as
Unicode code points (`substr`'s own unit in PostgreSQL and in Python `str`
indexing), and a per-code-point pass is the only way to keep an exact,
invertible position for every output character while still applying NFKC
compatibility folding (full-width forms, Arabic presentation forms, etc.).
The one thing this deliberately does not do is compose a *multi-code-point*
canonical sequence (e.g. a bare letter immediately followed by a combining
mark that Unicode would otherwise fold into one precomposed code point) —
Arabic diacritics are spacing combining marks with no precomposed Arabic
letter+diacritic form in common policy text, so this is not expected to
matter in practice, but it is an explicit, documented simplification, not an
unacknowledged gap.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

# ---------------------------------------------------------------------------
# N3 — letter unification tables
# ---------------------------------------------------------------------------

_ALEF_VARIANTS = "آأإٱٲٳٵ"  # آ أ إ ٱ ٲ ٳ ٵ -> ا
_ALEF_TARGET = "ا"
_YAA_VARIANTS = "ىی"  # ى (alef maksura), ی (farsi yeh) -> ي
_YAA_TARGET = "ي"
_TA_MARBUTA = "ة"  # ة
_HAA_TARGET = "ه"  # ه — only applied when unify_ta_marbuta=True

# ---------------------------------------------------------------------------
# N2 — deletions: combining marks (tashkeel) + tatweel
# ---------------------------------------------------------------------------

_TATWEEL = "ـ"

# ---------------------------------------------------------------------------
# N5 — bidi control / invisible formatting characters (deleted)
# ---------------------------------------------------------------------------

_BIDI_AND_INVISIBLE = frozenset(
    "​‌‍‎‏؜"  # ZWSP ZWNJ ZWJ LRM RLM ALM
    "‪‫‬‭‮"  # LRE RLE PDF LRO RLO
    "⁦⁧⁨⁩"  # LRI RLI FSI PDI
    "﻿"  # BOM / ZWNBSP
)

# ---------------------------------------------------------------------------
# N6 — punctuation/quote unification (Arabic/typographic -> ASCII)
# ---------------------------------------------------------------------------

_PUNCT_MAP: dict[str, str] = {
    "،": ",",  # ARABIC COMMA
    "؛": ";",  # ARABIC SEMICOLON
    "؟": "?",  # ARABIC QUESTION MARK
    "٪": "%",  # ARABIC PERCENT SIGN
    "٫": ".",  # ARABIC DECIMAL SEPARATOR
    "٬": ",",  # ARABIC THOUSANDS SEPARATOR
    "۔": ".",  # ARABIC FULL STOP
    "“": '"',
    "”": '"',
    "„": '"',
    "«": '"',  # «
    "»": '"',  # »
    "‘": "'",
    "’": "'",
    "–": "-",  # EN DASH
    "—": "-",  # EM DASH
}

# ---------------------------------------------------------------------------
# N4 — digit unification (Arabic-Indic + Extended Arabic-Indic -> ASCII)
# ---------------------------------------------------------------------------

_DIGIT_MAP: dict[str, str] = {}
for _i, _ch in enumerate("٠١٢٣٤٥٦٧٨٩"):
    _DIGIT_MAP[_ch] = str(_i)
for _i, _ch in enumerate("۰۱۲۳۴۵۶۷۸۹"):
    _DIGIT_MAP[_ch] = str(_i)
del _i, _ch


@dataclass(frozen=True)
class OffsetMap:
    """Bidirectional map between a normalized string and its original source.

    `normalized` is the N1-N7 output. `span_to_original(start, end)` answers
    the one question this exists for: given a match span in the normalized
    text, what original slice should be displayed/stored as the verbatim
    quote (I2's "every quote is verified literally against the original")?
    """

    normalized: str
    original_len: int
    _origin: tuple[int, ...]  # origin[i] = original code point index for normalized[i]
    _kept: frozenset[int]  # set of original indices that produced >=1 normalized char

    def span_to_original(self, start: int, end: int) -> tuple[int, int]:
        """Map a `[start, end)` span in `normalized` back to a `[lo, hi)` span
        in the original text such that the original slice contains (at
        least) every original character that produced `normalized[start:end]`,
        extended forward over any immediately-following original characters
        that were deleted entirely by normalization (e.g. trailing tashkeel)
        so the displayed quote reads as a whole segment rather than being
        cut mid-diacritic.
        """
        if not (0 <= start <= end <= len(self.normalized)):
            raise ValueError(f"span ({start}, {end}) out of range for normalized text")
        if start == end:
            lo = self._origin[start] if start < len(self._origin) else self.original_len
            return (lo, lo)
        lo = self._origin[start]
        hi = self._origin[end - 1] + 1
        while hi < self.original_len and hi not in self._kept:
            hi += 1
        return (lo, hi)

    def original_slice(self, start: int, end: int, original_text: str) -> str:
        lo, hi = self.span_to_original(start, end)
        return original_text[lo:hi]


def _fold_char(c: str, *, unify_ta_marbuta: bool) -> str:
    """N1 (per-code-point NFKC) + N3 letter unification for a single output
    character coming out of NFKC decomposition. Returns the folded character
    (N2/N4/N5/N6/N7 deletions and remaps happen in the caller, which needs to
    see "deleted" as a distinct outcome from "folded to this character").
    """
    if c in _ALEF_VARIANTS:
        return _ALEF_TARGET
    if c in _YAA_VARIANTS:
        return _YAA_TARGET
    if unify_ta_marbuta and c == _TA_MARBUTA:
        return _HAA_TARGET
    if c in _DIGIT_MAP:
        return _DIGIT_MAP[c]
    if c in _PUNCT_MAP:
        return _PUNCT_MAP[c]
    return c


def normalize(text: str, *, unify_ta_marbuta: bool = False) -> OffsetMap:
    """Run N1-N7 over `text`, returning the normalized string plus an
    `OffsetMap` back to `text`. `unify_ta_marbuta` is the one step the
    analysis source itself marks optional ("توحيد... التاء المربوطة
    اختيارياً") — default off, since it is lossier than the other steps and
    not needed for most matching.
    """
    out_chars: list[str] = []
    origin: list[int] = []
    kept: set[int] = set()
    last_was_space = False

    for i, orig_char in enumerate(text):
        # N1: per-code-point NFKC compatibility folding.
        for folded0 in unicodedata.normalize("NFKC", orig_char):
            # N2: delete combining marks (tashkeel) and tatweel.
            if unicodedata.combining(folded0) != 0 or folded0 == _TATWEEL:
                continue
            # N5: delete bidi control / invisible formatting characters.
            if folded0 in _BIDI_AND_INVISIBLE:
                continue
            # N3/N4/N6: letter/digit/punctuation unification.
            folded = _fold_char(folded0, unify_ta_marbuta=unify_ta_marbuta)
            # N7: collapse any run of whitespace (of any original kind) to a
            # single ASCII space.
            if folded.isspace():
                if last_was_space:
                    continue
                folded = " "
                last_was_space = True
            else:
                last_was_space = False
            out_chars.append(folded)
            origin.append(i)
            kept.add(i)

    return OffsetMap(
        normalized="".join(out_chars),
        original_len=len(text),
        _origin=tuple(origin),
        _kept=frozenset(kept),
    )
