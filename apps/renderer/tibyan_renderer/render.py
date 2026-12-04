"""Real Arabic PDF rendering for `core.reports` (B12b `#36`, B32b, and the
REPORT-REWRITE phase's full redesign).

REPORT-REWRITE replaces B32b's per-verdict dump (same global limitation
bullets repeated under all N verdicts, raw internal codes inline, no
header/summary, English quotes with no Arabic help) with the structure the
task itself specifies: header -> one-paragraph plain-language summary ->
a six-row verdict count table -> ordered finding cards (one per real,
non-"insufficient_evidence" verdict) -> ONE grouped table for every
"insufficient_evidence" claim (never one card each -- these are
by-construction technically unverifiable claims, not individually
meaningful findings) -> ONE global "حدود هذا الفحص" box -> an appendix
page (manifest/hash-chain, a glossary of every code actually used, a
plain-terms glossary, the methodology note) -> a footer with ONLY the
legal disclaimer. The CALLER (`tibyan.public_api.report_view.
build_report_view`, `apps/api`) computes every one of these groupings
once; this module only lays out whatever it is given -- it invents no
text, same as B32b before it.

**Arabic shaping, for real:** `pdf.set_text_shaping(use_shaping_engine=True)`
(fpdf2 2.9's real HarfBuzz integration, via the `uharfbuzz` dependency) —
not the older `arabic_reshaper`/`python_bidi` "pre-shape into presentation
forms + reverse into visual order" hack, which was prototyped first and
rejected here: HarfBuzz resolves Arabic letter-joining and ligatures using
the font's own GSUB/GPOS tables at the glyph-positioning layer, so the
rendered GLYPHS join/shape correctly either way this module tried, but
only real shaping lets a word's own real letters stay intact (the older
hack pre-splits them into separate presentation-form codepoints before
fpdf2 ever sees them). **Disclosed, real limitation found while verifying
this (`test_render.py`):** fpdf2's own `align="R"` layout still writes the
underlying PDF content stream in VISUAL (not logical) order for a shaped
RTL run, and its generated ToUnicode CMap occasionally drops or corrupts
the entry for a handful of glyphs (typically a word's final letter) —
both are real fpdf2-level behaviors, not something toggled by this
module. The rendered PAGE is correct (verified by rendering to PNG in the
B32b evidence); only a tool's bare text EXTRACTION of the hidden text
layer is affected, and only partially (every word's own letters are still
recoverable, see `test_render.py`'s own word-stem check).

**The font:** `assets/fonts/NotoNaskhArabic-Regular-static.ttf` — a static
(non-variable) instance of Google Fonts' Noto Naskh Arabic (SIL OFL 1.1,
`assets/fonts/OFL.txt`), generated once from the published variable font
via `fonttools.varLib.instancer` (`scripts/instance_arabic_font.py`) because
PDF embedding of a *variable* TrueType font is unreliable across readers;
a single static weight embeds cleanly and is all a report needs. Real,
embedded (not referenced) — `pdf.add_font(..., fname=...)` always embeds
the subset fpdf2 actually uses, verified in `test_render.py` by inspecting
the output PDF's own `/FontDescriptor`/`FontFile2` entries.

**No network, no I/O beyond the bundled font file.** The same input
dataclasses + `generated_at` always produce a PDF with the same visible
CONTENT (every rendered string, including the manifest's own
`sha256_hex`) — but NOT necessarily byte-identical PDF files: fpdf2's
internal object ordering/font-subsetting is not guaranteed byte-stable
across repeated calls (checked directly; see `test_render.py`'s own
docstring on this). This is why `core.reports.sha256` is a hash of the
underlying DATA (`tibyan.worker.stages._pdf_content_sha256`), never of
the PDF bytes themselves — the caller (`run_render_pdf`/`routes_audits.
get_report_pdf`) regenerates the PDF on demand from the same stored rows
instead of storing the body anywhere new, and the regenerated PDF's own
manifest text still shows the exact same stored hash either way.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from fpdf import FPDF

PDF_MAGIC = b"%PDF-"

_ASSETS_DIR = Path(__file__).resolve().parent / "assets" / "fonts"
_ARABIC_FONT_REGULAR_PATH = _ASSETS_DIR / "NotoNaskhArabic-Regular-static.ttf"
_ARABIC_FONT_BOLD_PATH = _ASSETS_DIR / "NotoNaskhArabic-Bold-static.ttf"

# I12: this project's own closed banned-phrase list (`doc/spec/banned-
# phrases.md`) — checked at render time as defense-in-depth (never the
# only check; `tests/test_render.py` also scans real rendered output).
_BANNED_SUBSTRINGS: tuple[str, ...] = (
    "مخالف",
    "باطل",
    "متوافق نظامياً",
    "score",
    "rating",
    "grade",
    "risk",
)

_GLOSS_LABEL_AR = "ترجمة تقريبية للتوضيح (ليست جزءًا من الدليل)"
_LEGAL_DISCLAIMER_AR = "تبيان — معلومات تقنية مرصودة، وليست رأياً قانونياً."
_SAMPLE_LABEL_AR = "عيّنة مسجَّلة من تشغيلة سابقة — ليست فحصاً حياً"


@dataclass(frozen=True)
class RLabeledCode:
    code: str
    label_ar: str


@dataclass(frozen=True)
class RQuote:
    text_original: str
    text_context: str | None = None
    gloss_ar: str | None = None


@dataclass(frozen=True)
class RVerdictCountRow:
    kind: str
    label_ar: str
    count: int
    meaning_ar: str
    highlighted: bool


@dataclass(frozen=True)
class RCoverageBucketRow:
    label_ar: str
    count: int


@dataclass(frozen=True)
class RHeader:
    site_domain: str
    site_url: str
    policy_url: str | None
    policy_source_ar: str
    generated_at_ar: str
    audit_id_short: str


@dataclass(frozen=True)
class RSummary:
    outcome_text_ar: str
    guidance_ar: str
    claims_analyzed: int
    verdict_counts: tuple[RVerdictCountRow, ...]
    claims_breakdown_ar: str | None = None
    coverage_sentence_ar: str | None = None
    coverage_buckets: tuple[RCoverageBucketRow, ...] = ()


@dataclass(frozen=True)
class RFindingCard:
    kind: str
    label_ar: str
    quote: RQuote | None
    observed_ar: str
    meaning_ar: str
    confidence_ar: str
    finding_limitations: tuple[RLabeledCode, ...] = ()


@dataclass(frozen=True)
class RInsufficientRow:
    topic_ar: str
    quote: RQuote
    reason_ar: str


@dataclass(frozen=True)
class RGlobalLimitsBox:
    sentences_ar: tuple[str, ...]
    codes: tuple[RLabeledCode, ...] = ()


@dataclass(frozen=True)
class RAppendix:
    audit_id: str
    mode: str
    template_version: str
    sha256_hex: str
    created_at_ar: str
    codes_glossary: tuple[RLabeledCode, ...]
    terms_glossary: tuple[tuple[str, str], ...]
    methodology_ar: str


@dataclass(frozen=True)
class RScopeInfo:
    """FINAL-POLISH-2 item 3(i): "ما الذي فُحص" -- real pages opened,
    the fixed real visitor state tested, and real duration when known."""

    pages_opened: int
    visitor_state_ar: str
    duration_ar: str | None
    segments_analyzed_ar: str | None = None


@dataclass(frozen=True)
class RExternalPartyRow:
    domain: str
    organisation_ar: str | None
    is_first_party: bool
    connections: int


@dataclass(frozen=True)
class RWhatWeObserved:
    parties: tuple[RExternalPartyRow, ...]
    cookie_count: int
    local_storage_count: int


@dataclass(frozen=True)
class RReportView:
    header: RHeader
    summary: RSummary
    findings: tuple[RFindingCard, ...]
    insufficient: tuple[RInsufficientRow, ...]
    global_limits: RGlobalLimitsBox
    appendix: RAppendix
    is_demo_sample: bool = False
    scope: RScopeInfo | None = None
    what_we_observed: RWhatWeObserved | None = None
    action_guidance: tuple[str, ...] = ()


@dataclass(frozen=True)
class RenderedPdf:
    body: bytes
    sha256: bytes


_PLACEHOLDER_BRACKETS: tuple[str, ...] = ("[", "]", "{", "}")


def _check_no_banned_substrings(text: str) -> None:
    lowered = text.lower()
    for banned in _BANNED_SUBSTRINGS:
        if banned in text or banned in lowered:
            raise ValueError(f"I12: banned phrase {banned!r} in PDF input text {text!r}")
    # Task item C5 (generalised): a literal "[...]"/"{...}" bracket in text
    # this module is asked to render means some caller-side template
    # placeholder (e.g. the real `scope_documents_limited` catalogue label
    # "اقتصر الفحص على الوثائق: [القائمة]" this phase found unresolved)
    # never got filled in or dropped before reaching here. Caught as a real
    # defense-in-depth error, not silently rendered.
    for bracket in _PLACEHOLDER_BRACKETS:
        if bracket in text:
            raise ValueError(f"unresolved template placeholder bracket {bracket!r} in: {text!r}")


class _Doc:
    """Thin wrapper around `FPDF` so the layout code below reads as a list
    of plain calls, not font/size bookkeeping repeated at every call site.
    """

    def __init__(self) -> None:
        self.pdf = FPDF(format="A4", unit="mm")
        self.pdf.set_auto_page_break(auto=True, margin=15)
        self.pdf.add_font("NotoNaskhArabic", "", str(_ARABIC_FONT_REGULAR_PATH))
        self.pdf.add_font("NotoNaskhArabic", "B", str(_ARABIC_FONT_BOLD_PATH))
        self.pdf.set_text_shaping(use_shaping_engine=True)
        self.pdf.add_page()

    def text(self, s: str, *, size: float = 10.5, style: str = "", gap: float = 1.2) -> None:
        _check_no_banned_substrings(s)
        self.pdf.set_font("NotoNaskhArabic", style=style, size=size)
        self.pdf.multi_cell(0, 6, text=s, align="R", new_x="LMARGIN", new_y="NEXT")
        if gap:
            self.pdf.ln(gap)

    def hr(self) -> None:
        y = self.pdf.get_y()
        self.pdf.set_draw_color(210, 210, 210)
        self.pdf.line(self.pdf.l_margin, y, self.pdf.w - self.pdf.r_margin, y)
        self.pdf.ln(3)

    def card_start(self) -> float:
        return self.pdf.get_y()

    def render_boxed(
        self,
        render_fn: Callable[[_Doc], None],
        *,
        fill: tuple[int, int, int] = (247, 247, 247),
        trailing_gap: float = 4.0,
    ) -> None:
        """Renders `render_fn`'s content inside a border sized to exactly
        that content, NEVER split across a page boundary — a real,
        visible bug this fixes (task item C4): a card/box whose own
        content happened to straddle fpdf2's automatic page break left
        `box()`'s own `start_y` pointing at the PREVIOUS page while
        `get_y()` (`end_y`) was read on the NEW one, so `end_y - start_y`
        came out negative/nonsensical and `pdf.rect()` drew a huge,
        empty-looking border on the second page instead of a tight one
        around real content.

        Uses fpdf2 2.9's own `offset_rendering()` (a real dry-run: it
        executes the exact same drawing calls against the real `FPDF`
        object, records whether `self.pdf.page_break_trigger` would have
        been crossed, then truly rewinds all of that back out) to decide
        BEFORE drawing anything for real whether this content fits in
        the remaining space on the current page. If it does not, a page
        break happens first — so the content, and therefore its box, is
        always confined to a single page, and `box()`'s own `start_y`/
        `end_y` are always real coordinates on the SAME page.
        """
        with self.pdf.offset_rendering() as recorder:
            real_pdf = self.pdf
            self.pdf = recorder  # type: ignore[assignment] # FPDFRecorder proxies FPDF for the duration of this measurement pass
            try:
                render_fn(self)
            finally:
                self.pdf = real_pdf
        if recorder.page_break_triggered:
            self.pdf.add_page()
        start_y = self.card_start()
        render_fn(self)
        self.box(start_y, fill=fill)
        if trailing_gap:
            self.pdf.ln(trailing_gap)

    def box(self, start_y: float, *, fill: tuple[int, int, int] = (247, 247, 247)) -> None:
        """An outline-only card border, drawn around text already written
        above it. Deliberately NEVER a solid fill ("style='F'"): fpdf2
        draws shapes in call order, so a filled rect issued AFTER the text
        (the only order possible here, since the box's own height depends
        on how much text it ends up containing) paints directly over that
        text instead of behind it -- a real bug this exact rewrite hit and
        fixed. `fill` is kept as a parameter (used as the border's own
        colour) only so call sites distinguishing card "kinds" by colour
        do not all need rewriting.
        """
        end_y = self.pdf.get_y()
        self.pdf.set_draw_color(*fill)
        self.pdf.rect(
            self.pdf.l_margin - 2, start_y - 2,
            self.pdf.w - self.pdf.l_margin - self.pdf.r_margin + 4, end_y - start_y + 4,
            style="D",
        )
        self.pdf.set_draw_color(210, 210, 210)


def _normalize_display_text(s: str) -> str:
    """Task item C3: collapses runs of whitespace/newlines into single
    spaces for DISPLAY only — the real stored quote text, its span offsets
    and the audit's own hash chain (`core.claims.quote_text`, `evid.
    documents`, `core.reports.sha256_hex`) are never touched; this is a
    presentation-layer copy, built fresh from the real text on every
    render."""
    return " ".join(s.split())


def _render_quote(doc: _Doc, quote: RQuote) -> None:
    shown = _normalize_display_text(quote.text_context or quote.text_original)
    doc.text(f'"{shown}"', size=9.5, gap=0.8)
    if quote.gloss_ar:
        doc.text(f"{_GLOSS_LABEL_AR}: {quote.gloss_ar}", size=8.5, gap=1.2)


def _render_finding_card_body(doc: _Doc, f: RFindingCard, index: int) -> None:
    doc.text(f"{index}. {f.label_ar}", size=12.5, style="B", gap=0.8)
    if f.quote is not None:
        doc.text("ماذا تقول السياسة:", size=9.5, style="B", gap=0.3)
        _render_quote(doc, f.quote)
    doc.text(f"ماذا رصدنا: {f.observed_ar}", size=9.5, gap=0.8)
    doc.text(f"ماذا يعني ذلك: {f.meaning_ar}", size=9.5, gap=0.8)
    doc.text(f"مدى الثقة: {f.confidence_ar}", size=9.5, gap=0.8)
    if f.finding_limitations:
        names = "، ".join(c.label_ar for c in f.finding_limitations)
        doc.text(f"ملاحظة خاصة بهذه الحالة: {names}", size=8.5, gap=0.8)


def render_report_pdf(
    *,
    view: RReportView,
    generated_at_unused: None = None,
) -> RenderedPdf:
    """Renders the real report described by `view` (see module docstring
    for the full section order) and returns both the exact bytes and
    their SHA-256 digest. `generated_at_unused` only exists so a caller
    passing the old keyword during a transition does not hard-crash; it
    has no effect (every timestamp already lives inside `view` as a
    pre-formatted Arabic string -- this module never calls `now()`).
    """
    for font_path in (_ARABIC_FONT_REGULAR_PATH, _ARABIC_FONT_BOLD_PATH):
        if not font_path.exists():
            raise FileNotFoundError(
                f"Arabic font not found at {font_path} -- see this module's own docstring"
            )

    doc = _Doc()

    # A. Header
    doc.text("تقرير تدقيق تبيان", size=19, style="B", gap=1.5)
    doc.text(f"الموقع: {view.header.site_domain} — {view.header.site_url}", size=9.5, gap=0.3)
    if view.header.policy_url:
        doc.text(
            f"سياسة الخصوصية المحلَّلة: {view.header.policy_url} ({view.header.policy_source_ar})",
            size=9.5, gap=0.3,
        )
    doc.text(f"التاريخ: {view.header.generated_at_ar}", size=9.5, gap=0.3)
    doc.text(f"معرّف الفحص: {view.header.audit_id_short}", size=8.5, gap=2)
    if view.scope is not None:
        scope_parts = [f"عدد الصفحات المفحوصة: {view.scope.pages_opened}", view.scope.visitor_state_ar]
        if view.scope.duration_ar:
            scope_parts.append(f"المدة: {view.scope.duration_ar}")
        doc.text("ما الذي فُحص: " + "، ".join(scope_parts), size=9, gap=0.3)
        if view.scope.segments_analyzed_ar:
            doc.text(view.scope.segments_analyzed_ar, size=8.5, gap=0.3)
    doc.hr()

    # B. الخلاصة
    def _render_summary_body(d: _Doc) -> None:
        d.text("الخلاصة", size=13.5, style="B", gap=1)
        d.text(view.summary.outcome_text_ar, size=11, style="B", gap=0.8)
        d.text(f"عدد الادعاءات المحلَّلة: {view.summary.claims_analyzed}", size=9.5, gap=0.3)
        if view.summary.claims_breakdown_ar:
            d.text(view.summary.claims_breakdown_ar, size=8.5, gap=0.3)
        if view.summary.coverage_sentence_ar:
            d.text(view.summary.coverage_sentence_ar, size=8.5, gap=0.3)
        for bucket in view.summary.coverage_buckets:
            d.text(f"— {bucket.label_ar}: {bucket.count}", size=8.5, gap=0.2)
        counted = [c for c in view.summary.verdict_counts if c.count > 0]
        if counted:
            counts_line = "، ".join(f"{c.label_ar}: {c.count}" for c in counted)
            d.text(counts_line, size=9.5, gap=0.8)
        d.text(view.summary.guidance_ar, size=9.5, gap=0.8)

    doc.render_boxed(_render_summary_body, fill=(120, 160, 200), trailing_gap=5)

    # C. جدول الأحكام
    doc.text("توزيع الأحكام", size=12.5, style="B", gap=1)
    for row in view.summary.verdict_counts:
        style = "B" if row.highlighted else ""
        doc.text(f"{row.label_ar}: {row.count} — {row.meaning_ar}", size=9, style=style, gap=0.5)
    doc.pdf.ln(3)

    # C2. ما رصدناه عن الموقع — حقائق مستقلة عن الادعاءات (item 3.ii)
    if view.what_we_observed is not None:
        wwo = view.what_we_observed
        doc.text("ما رصدناه عن الموقع", size=12.5, style="B", gap=1)
        if wwo.parties:
            for p in wwo.parties:
                party_label = "طرف أول (الموقع نفسه)" if p.is_first_party else "طرف ثالث"
                org_part = f" ({p.organisation_ar})" if p.organisation_ar else ""
                doc.text(
                    f"اتصل الموقع بـ{p.domain}{org_part} — {party_label} — "
                    f"{p.connections} اتصالاً مرصوداً",
                    size=9, gap=0.3,
                )
        doc.text(
            f"كوكيز مرصودة: {wwo.cookie_count} — عناصر تخزين محلي مرصودة: {wwo.local_storage_count}",
            size=9, gap=0.8,
        )

    # C3. ماذا يمكنك أن تفعل — سطر واحد محايد لكل نوع حكم ظهر فعلياً (item 3.iii)
    if view.action_guidance:
        doc.text("ماذا يمكنك أن تفعل", size=12.5, style="B", gap=1)
        for line in view.action_guidance:
            doc.text(f"• {line}", size=9, gap=0.4)
        doc.pdf.ln(2)

    # D. الحالات، مرتبة
    if view.findings:
        doc.text("الحالات المرصودة", size=13.5, style="B", gap=1.5)
        for i, f in enumerate(view.findings, start=1):

            def _render_finding(d: _Doc, f: RFindingCard = f, i: int = i) -> None:
                _render_finding_card_body(d, f, i)

            doc.render_boxed(_render_finding)

    # D (insufficient, grouped — ONE table, never one card each). Task item
    # C3: each claim appears exactly ONCE here — no separate truncated
    # "topic" heading repeating the same sentence the full quote right
    # below it already shows (`row.topic_ar` still exists on the shared
    # dataclass for the on-screen report's own two-COLUMN table, where the
    # same duplication concern does not apply).
    if view.insufficient:
        doc.text("ادعاءات غير قابلة للتحقق التقني", size=13.5, style="B", gap=1)
        doc.text(view.insufficient[0].reason_ar, size=9, gap=1.5)
        for irow in view.insufficient:

            def _render_insufficient(d: _Doc, irow: RInsufficientRow = irow) -> None:
                _render_quote(d, irow.quote)

            doc.render_boxed(_render_insufficient, fill=(200, 180, 120), trailing_gap=2.5)

    # E. حدود هذا الفحص — ONCE
    doc.pdf.add_page()

    def _render_limits_body(d: _Doc) -> None:
        d.text("حدود هذا الفحص", size=13.5, style="B", gap=1)
        if view.global_limits.sentences_ar:
            for sentence in view.global_limits.sentences_ar:
                d.text(f"• {sentence}", size=9.5, gap=0.5)
        else:
            d.text("لا حدود إضافية مسجَّلة لهذا الفحص.", size=9.5, gap=0.5)

    doc.render_boxed(_render_limits_body, fill=(200, 120, 120), trailing_gap=5)

    # H. appendix
    doc.text("ملحق تقني", size=13.5, style="B", gap=1.5)
    doc.text("ملخّص سلسلة التجزئة", size=11, style="B", gap=0.5)
    doc.text(f"معرّف الفحص الكامل: {view.appendix.audit_id}", size=8.5, gap=0.2)
    doc.text(f"الوضع: {view.appendix.mode}", size=8.5, gap=0.2)
    doc.text(f"إصدار القالب: {view.appendix.template_version}", size=8.5, gap=0.2)
    doc.text(f"بصمة SHA-256: {view.appendix.sha256_hex}", size=8.5, gap=0.2)
    doc.text(f"وقت الإصدار: {view.appendix.created_at_ar}", size=8.5, gap=2)

    if view.appendix.codes_glossary:
        doc.text("الرموز التقنية المستخدمة في هذا التقرير", size=11, style="B", gap=0.5)
        for c in view.appendix.codes_glossary:
            doc.text(f"• {c.code}: {c.label_ar}", size=8.5, gap=0.3)
        doc.pdf.ln(2)

    doc.text("مصطلحات", size=11, style="B", gap=0.5)
    for term, definition in view.appendix.terms_glossary:
        doc.text(f"• {term}: {definition}", size=8.5, gap=0.3)
    doc.pdf.ln(2)

    doc.text("ملاحظة منهجية", size=11, style="B", gap=0.5)
    doc.text(view.appendix.methodology_ar, size=9, gap=2)

    # I. Footer — legal disclaimer only; the demo/sample label appears
    # ONLY when the caller explicitly marked this as a recorded sample
    # (never on a real completed audit's own report, task defect #6).
    if view.is_demo_sample:
        doc.text(_SAMPLE_LABEL_AR, size=8, gap=0.5)
    doc.text(_LEGAL_DISCLAIMER_AR, size=8, gap=0)

    body = bytes(doc.pdf.output())
    assert body.startswith(PDF_MAGIC), "fpdf2 must always produce a real %PDF- stream"
    return RenderedPdf(body=body, sha256=hashlib.sha256(body).digest())


__all__ = [
    "RAppendix",
    "RFindingCard",
    "RGlobalLimitsBox",
    "RHeader",
    "RInsufficientRow",
    "RLabeledCode",
    "RQuote",
    "RReportView",
    "RSummary",
    "RVerdictCountRow",
    "RenderedPdf",
    "render_report_pdf",
]
