"""POL-10: تقطيع ذكي للسياسات الطويلة مع تتبّع الأقسام — Analysis/Detailed
Analysis 4.txt §5.3(د):

> التقسيم بهرمية العناوين. القسم الأكبر من الحد يُجزَّأ عند حدود الجمل مع
> تراكب. حد الرموز لكل مقطع غير معروف حتى وصول provider_profile. فاصل
> الجمل العربي: . ؟ ! ؛ ۔ وسطر جديد، مع استثناء الترقيم القانوني (1. وأ.
> و(ب)). كل مقطع يحمل section_path وإزاحة أساسه في الوثيقة.

Pure domain code: no I/O, no clock, no randomness, no framework import
(`domain-is-pure` import-linter contract). Offsets are code-point (Unicode)
offsets throughout — the same unit `core.document_norms.offset_map_z` and
PostgreSQL `substr` already use (Analysis 4 §5.3ب), so a `Segment.base_offset`
is directly usable against the stored `text_original` with no conversion.

**Disclosed scope (B17):** this module has no real consumer in the pipeline
yet — the real multi-chunk, per-segment LLM `extract_claims` chain it exists
to feed does not exist either (`tibyan.worker.stages.run_extract_claims` is
still the B8 single-known-claim thin slice, blocked on the same live-LLM-
quota gap as every other real-extraction gap, `doc/OPEN_QUESTIONS.md#37`).
Building and exhaustively testing the pure chunking logic now, ahead of that
chain, mirrors how `tibyan.domain.predicates` was built and tested long
before E2-E5's real event pipeline existed (see that module's own docstring)
— nothing here is wired into a stage that does not itself exist.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

# §5.3(د): "القيمة المبدئية متحفظة" — conservative placeholder until a real
# `provider_profile.max_context_tokens` arrives (same "ابتدائي يُعاير"
# discipline as `doc/spec/gates.md`'s 0.92 fuzzy-match threshold).
# ~4000 code points ≈ 1000 tokens at a conservative ~4 chars/token for mixed
# Arabic/English legal text — recorded as `doc/ASSUMPTIONS.md#A-B17-1`.
DEFAULT_MAX_CHARS = 4000
DEFAULT_OVERLAP_CHARS = 200

# §5.3(د)'s literal separator set: ". ? ! ; ۔" (ASCII `.?!;` plus the Arabic
# question mark ؟ U+061F, Arabic semicolon ؛ U+061B, and Urdu/Arabic full
# stop ۔ U+06D4) plus newline (handled separately below, never consuming a
# "legal numbering" exception check since it is never `.`).
_SENTENCE_END_CHARS: frozenset[str] = frozenset(".?!;؟؛۔")

_DIGIT_TOKEN_RE = re.compile(r"[0-9٠-٩]+\Z")
_SINGLE_ARABIC_LETTER_RE = re.compile(r"[ء-ي]\Z")


@dataclass(frozen=True)
class Heading:
    """One detected heading. `offset` is the code-point offset in the
    document's own `text_original` where the heading's own text begins —
    `level` is a 1-based nesting depth (h1=1, h2=2, ...), matching the "هرمية
    العناوين" the spec names (not any specific HTML tag).
    """

    level: int
    text: str
    offset: int

    def __post_init__(self) -> None:
        if self.level < 1:
            raise ValueError("Heading.level must be >= 1")
        if self.offset < 0:
            raise ValueError("Heading.offset must be >= 0")


@dataclass(frozen=True)
class Segment:
    """One output chunk. `base_offset` + `text` is enough to recompute the
    original span: `document_text[base_offset : base_offset + len(text)] ==
    text` always holds (the mandatory reconstruction property, mirroring
    POL-05's own `offset_map` property test) — `segment_document` never
    copies or rewrites a single character.
    """

    section_path: tuple[str, ...]
    text: str
    base_offset: int


def _is_legal_numbering_marker(text: str, period_pos: int) -> bool:
    """§5.3(د)'s "الترقيم القانوني" exception: True iff the token immediately
    preceding the `.` at *period_pos* (no intervening whitespace) is either a
    bare digit sequence (`"1."`) or a single Arabic letter (`"أ."`) — i.e.
    the `.` closes a list marker, not a sentence.
    """
    start = period_pos
    while start > 0 and not text[start - 1].isspace():
        start -= 1
    token = text[start:period_pos]
    if not token:
        return False
    return bool(_DIGIT_TOKEN_RE.match(token) or _SINGLE_ARABIC_LETTER_RE.match(token))


def split_sentences(text: str) -> list[tuple[int, int]]:
    """Split *text* into contiguous, non-overlapping `(start, end)` spans at
    the §5.3(د) sentence boundaries, honouring the legal-numbering exception.
    The spans always cover `[0, len(text))` exactly and in order — this is
    the property every caller (and every test in this module) relies on.
    """
    spans: list[tuple[int, int]] = []
    start = 0
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        if ch == "\n":
            spans.append((start, i + 1))
            start = i + 1
            i += 1
            continue
        if ch in _SENTENCE_END_CHARS:
            if ch == "." and _is_legal_numbering_marker(text, i):
                i += 1
                continue
            spans.append((start, i + 1))
            start = i + 1
            i += 1
            continue
        i += 1
    if start < n:
        spans.append((start, n))
    return spans


def _headed_sections(
    text: str, headings: Sequence[Heading]
) -> list[tuple[tuple[str, ...], int, int]]:
    """§5.3(د)'s heading-hierarchy split: one `(section_path, start, end)`
    tuple per section, covering `[0, len(text))` exactly. A heading at
    *level* L closes every open heading at level >= L (a sibling replaces,
    a shallower heading resets deeper nesting) — standard outline semantics.
    Text before the first heading (or the whole document, if *headings* is
    empty) is its own section with an empty `section_path`.
    """
    if not headings:
        return [((), 0, len(text))]
    ordered = sorted(headings, key=lambda h: h.offset)
    sections: list[tuple[tuple[str, ...], int, int]] = []
    if ordered[0].offset > 0:
        sections.append(((), 0, ordered[0].offset))
    stack: list[tuple[int, str]] = []
    for idx, h in enumerate(ordered):
        while stack and stack[-1][0] >= h.level:
            stack.pop()
        stack.append((h.level, h.text))
        path = tuple(t for _, t in stack)
        end = ordered[idx + 1].offset if idx + 1 < len(ordered) else len(text)
        sections.append((path, h.offset, end))
    return sections


def _chunk_span(
    text: str, span_start: int, span_end: int, *, max_chars: int, overlap_chars: int
) -> list[tuple[int, int]]:
    """Split one `[span_start, span_end)` range of *text* into
    sentence-aligned chunks no longer than *max_chars* (a single sentence
    longer than *max_chars* is kept whole — never cut mid-sentence), with
    consecutive chunks overlapping by roughly *overlap_chars*.
    """
    section_text = text[span_start:span_end]
    if len(section_text) <= max_chars:
        return [(span_start, span_end)]

    sentences = split_sentences(section_text)
    if not sentences:
        return [(span_start, span_end)]

    chunks: list[tuple[int, int]] = []
    idx = 0
    n_sent = len(sentences)
    while idx < n_sent:
        chunk_start_rel = sentences[idx][0]
        end_idx = idx
        while end_idx < n_sent and (sentences[end_idx][1] - chunk_start_rel) <= max_chars:
            end_idx += 1
        if end_idx == idx:
            # a single sentence longer than max_chars: keep it whole anyway.
            end_idx = idx + 1
        chunk_end_rel = sentences[end_idx - 1][1]
        chunks.append((span_start + chunk_start_rel, span_start + chunk_end_rel))
        if end_idx >= n_sent:
            break
        # Overlap: step back from the chunk's last sentence while the
        # covered tail is still under overlap_chars, but never past idx.
        back = end_idx - 1
        while back > idx and (chunk_end_rel - sentences[back][0]) < overlap_chars:
            back -= 1
        idx = back if back > idx else idx + 1
    return chunks


def segment_document(
    text: str,
    headings: Sequence[Heading] = (),
    *,
    max_chars: int = DEFAULT_MAX_CHARS,
    overlap_chars: int = DEFAULT_OVERLAP_CHARS,
) -> list[Segment]:
    """The full POL-10 pipeline: heading-hierarchy split, then sentence-
    aligned re-chunking of any section longer than *max_chars*, with
    overlap. Every returned `Segment.text` is a literal, uncopied slice of
    *text* (the reconstruction property holds by construction, not merely
    by test).
    """
    segments: list[Segment] = []
    for path, start, end in _headed_sections(text, headings):
        for c_start, c_end in _chunk_span(
            text, start, end, max_chars=max_chars, overlap_chars=overlap_chars
        ):
            segments.append(
                Segment(section_path=path, text=text[c_start:c_end], base_offset=c_start)
            )
    return segments


__all__ = [
    "DEFAULT_MAX_CHARS",
    "DEFAULT_OVERLAP_CHARS",
    "Heading",
    "Segment",
    "segment_document",
    "split_sentences",
]
