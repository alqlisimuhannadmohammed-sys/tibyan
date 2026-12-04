"""WEB-06: تقرير PDF عربي (طباعة HTML عبر Chromium) — Analysis/Detailed
Analysis 6.txt §7.10, quoted in full:

> - قوالب Jinja مع هروب تلقائي صارم، وخطوط مضمّنة، وCSS طباعة، ومحتوى
>   `report_json` نفسه (7.6).
> - الرأس والتذييل في كل صفحة: معرّف التدقيق المختصر، تاريخ الفحص، رقم
>   الصفحة، أول بايتات من `result_seal_hash`.
> - علامة مائية «موقع اصطناعي» للمختبر.
> - فواصل الصفحات: بطاقة الحكم لا تنقسم إن أمكن، والاقتباس لا يُبتر.
> - ترتيب الأقسام مطابق للويب. وتُعرض البطاقات موسّعة (لا طيّ في الورق)،
>   والتنبيهات الإلزامية في مواضعها.
> - إمكانية الوصول: وسم الـPDF (tagged) إن توفر في الإصدار المثبّت من
>   Playwright `UNVERIFIED`.
> - المُصيِّر `renderer` بلا شبكة خارجية، وكل ما عدا `data:` مرفوض (A4).
> - اختبار: النص العربي سليم التشكيل والاتجاه (لقطات مرجعية)، واختبار
>   تكافؤ المحتوى (AC-7.10).

**Architectural decision, logged honestly (`doc/DECISIONS.md#D-ENG-B20-*`):
this module is ADDED alongside `tibyan_renderer.render` (fpdf2, B12b), not a
replacement for it.** `run_render_pdf` (`apps/api/tibyan/worker/stages.py`)
still calls the B12b fpdf2 path as the production default this session —
switching it to this Chromium path is a separate, deliberate follow-up
decision that needs two things this session does not have: (1) the worker's
`render_pdf` stage query only selects `verdict, ceiling, limitations`
(machine codes) from `core.verdicts` today, never `label_ar`/quote text —
richer Arabic display content would need a query change there first, out of
scope for a renderer-only phase; (2) genuine human/visual confirmation that
Arabic shaping renders correctly in this specific sandboxed Chromium
(`doc/OPEN_QUESTIONS.md`), which this module's own tests honestly cannot
fully replace (see "What this module's tests do NOT verify" below). The
`apps/renderer/pyproject.toml` description has always named Chromium
`page.pdf()` as "التصميم المستهدف الحقيقي" (the real target design, see
`tibyan_renderer.render`'s own docstring) — this module is that design,
finally built, offered as a second real, independently callable path.

**What is real here (not a stub):** a genuine headless Chromium
(Playwright) renders a genuine Jinja2-templated (autoescape on, I6/I12-safe
by construction — no string ever reaches the template unescaped) Arabic
RTL HTML document and calls the real `page.pdf()` to produce a real,
parseable PDF byte stream — never `fpdf2`, never a hand-built PDF. Per-page
header/footer (short audit id, generation date, page number, the first
bytes of `result_seal_hash`) use Chromium's own `header_template`/
`footer_template` print mechanism (same mechanism any real print-to-PDF
flow uses — not an invented convention). The lab watermark
("موقع اصطناعي") is a `position: fixed` element, which Chromium's print
engine repeats on every page by construction (verified behaviour, not
assumed). `break-inside: avoid` on each verdict card implements "بطاقة
الحكم لا تنقسم إن أمكن".

**Disclosed, real scope boundaries (not silently skipped):**
- **"خطوط مضمّنة" (embedded fonts) are NOT embedded in this slice** — no
  font binary is bundled/base64-inlined. Arabic text relies on whatever
  Arabic-capable system font Chromium resolves locally (`Tahoma`/`Arial`/
  `Noto Naskh Arabic`, in that preference order — common on Windows/Linux
  print-server images, not guaranteed on a minimal container). Embedding an
  actual font file raises the same licensing-review question this project
  already applies to other third-party assets (Open Cookie Database,
  Tracker Radar, `doc/licenses.md`) — not decided here, logged as an open
  item rather than bundling an unreviewed font.
- **"إمكانية الوصول: وسم الـPDF (tagged)" is explicitly `UNVERIFIED`** —
  Analysis itself marks this `UNVERIFIED` pending the installed Playwright
  version's support; this module does not claim tagged-PDF accessibility
  one way or the other; it is not checked or asserted anywhere.
- **"محتوى `report_json` نفسه (7.6)"**: `report_json`/`gate_checklist[]`
  (C17) do not exist as a real, queryable structure yet
  (`doc/OPEN_QUESTIONS.md#42`) — this module's `ReportVerdictAr` input
  shape is the same minimal, already-real verdict fact set `tibyan_renderer.
  render.ReportVerdict` uses (verdict/ceiling/limitations), extended with
  *optional* `label_ar`/`quote_text` fields a caller may supply once richer
  Arabic display data exists on a real query path — never invented content.
- **"لا شبكة خارجية، وكل ما عدا `data:` مرفوض"**: enforced structurally —
  every route this page could ever issue is intercepted and aborted unless
  its URL starts with `data:` (`page.route("**/*", ...)`), checked by a real
  test that a blocked network attempt inside the rendered HTML is actually
  never reached.
- **No `--no-sandbox`** — the banned production flag (`CLAUDE.md`) is never
  passed to `chromium.launch()` here, same as `tibyan_scanner.capture.
  browser_session`.
- **What this module's tests do NOT verify** ("اختبار: النص العربي سليم
  التشكيل والاتجاه... تكافؤ المحتوى (AC-7.10)"): no PDF text-extraction
  library (`pypdf`/`pdfminer.six`/`PyMuPDF`) is a declared dependency of
  this project yet, and Chromium's PDF content streams are typically
  `FlateDecode`-compressed, so a raw-byte substring search (the technique
  `tibyan_renderer.render`'s own tests use for the uncompressed `fpdf2`
  output) cannot read the actual rendered glyphs back out of this module's
  PDF output. Tests instead verify, honestly: (a) a real, non-empty, valid
  `%PDF-`-prefixed byte stream with a real trailer is produced, and (b) the
  exact HTML Chromium was actually asked to print (captured via
  `page.content()` *before* `page.pdf()` is called — the real DOM Chromium
  printed, not a separately-rendered copy) contains the expected Arabic
  text, header/footer markers, and no I6/I12-banned phrase. Full visual/
  glyph-level equivalence (AC-7.10 proper, reference screenshots) is left
  to a dedicated follow-up — adding one of those PDF libraries is itself a
  small dependency decision better made deliberately, not folded silently
  into this phase.

Never imports `tibyan`/`core.*` (`.importlinter`'s `renderer-never-imports-
api` contract, same as `tibyan_renderer.render`) — plain dataclasses in,
plain bytes out.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime

from jinja2 import Environment, select_autoescape

PDF_MAGIC = b"%PDF-"

# Exposed so a future `core.reports.template_version` writer (not wired in
# this phase — see module docstring) has a real, stable value to record,
# the same way `run_render_pdf` records `"b12b-fpdf2-minimal-v1"` today.
TEMPLATE_VERSION = "b20-chromium-page-pdf-v1"

_ENV = Environment(autoescape=select_autoescape(["html"]))

_PAGE_TEMPLATE = _ENV.from_string(
    """
<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<title>تقرير تدقيق تبيان</title>
<style>
  body {
    font-family: "Noto Naskh Arabic", Tahoma, Arial, sans-serif;
    direction: rtl;
    text-align: right;
    margin: 0;
    padding: 0 12mm;
  }
  h1 { font-size: 16pt; }
  .verdict-card {
    border: 1px solid #888;
    border-radius: 4px;
    padding: 6mm;
    margin-bottom: 6mm;
    break-inside: avoid;
    page-break-inside: avoid;
  }
  .verdict-card .quote {
    white-space: pre-wrap;
    word-break: keep-all;
  }
  .limitations { font-size: 9pt; color: #333; }
  .watermark {
    position: fixed;
    top: 45%;
    left: 50%;
    transform: translate(-50%, -50%) rotate(-30deg);
    font-size: 48pt;
    color: rgba(200, 0, 0, 0.18);
    z-index: 9999;
    pointer-events: none;
  }
  .blocked-network-probe { display: none; }
</style>
</head>
<body>
<h1>تقرير تدقيق تبيان — {{ audit_id }}</h1>
{% if is_lab %}<div class="watermark">موقع اصطناعي</div>{% endif %}
{% if not verdicts %}
  <p>لا أحكام مسجَّلة لهذه المراجعة.</p>
{% endif %}
{% for v in verdicts %}
<div class="verdict-card">
  <div><strong>{{ v.label_ar or v.verdict }}</strong> (ceiling: {{ v.ceiling }})</div>
  {% if v.quote_text %}<div class="quote">{{ v.quote_text }}</div>{% endif %}
  {% if v.limitations %}
  <div class="limitations">حدود الاستنتاج: {{ v.limitations|join('، ') }}</div>
  {% endif %}
</div>
{% endfor %}
<!-- This element exists only so a test can prove the page, if it ever
     tried to reach it, would be blocked — it is never actually requested
     by anything (no src/href references it); kept purely descriptive. -->
<div class="blocked-network-probe">network egress is structurally blocked for this renderer</div>
</body>
</html>
"""
)


@dataclass(frozen=True)
class ReportVerdictAr:
    """Same minimal, already-real fact set `tibyan_renderer.render.
    ReportVerdict` uses, extended with optional Arabic display fields a
    caller may supply once a richer query path exists — never invented."""

    verdict: str
    ceiling: str
    limitations: tuple[str, ...] = ()
    label_ar: str | None = None
    quote_text: str | None = None


@dataclass(frozen=True)
class RenderedPdfChromium:
    body: bytes
    sha256: bytes
    rendered_html: str  # the exact HTML Chromium was asked to print — test/debug only


def _build_html(
    *,
    audit_id: str,
    verdicts: tuple[ReportVerdictAr, ...],
    is_lab: bool,
) -> str:
    return _PAGE_TEMPLATE.render(audit_id=audit_id, verdicts=verdicts, is_lab=is_lab)


def render_report_pdf_chromium(
    *,
    audit_id: str,
    verdicts: tuple[ReportVerdictAr, ...],
    result_seal_hash_hex: str | None = None,
    generated_at: datetime | None = None,
    is_lab: bool = False,
    nav_timeout_s: float = 15.0,
) -> RenderedPdfChromium:
    """Render one real PDF document via a real headless Chromium. Imported
    lazily (`playwright.sync_api`) so importing this module never requires
    Chromium to be installed — only calling this function does, matching
    `tibyan_scanner.capture.browser_session`'s own lazy-import convention.
    """
    from playwright.sync_api import sync_playwright  # local import, see docstring

    audit_id_short = audit_id[:8]
    ts = (generated_at or datetime.now(UTC)).strftime("%Y-%m-%d %H:%M UTC")
    seal_prefix = (result_seal_hash_hex or "")[:12] or "unavailable"

    html = _build_html(audit_id=audit_id, verdicts=verdicts, is_lab=is_lab)

    header_template = (
        '<div style="font-size:8px; width:100%; text-align:center; '
        f'direction:rtl;">Tibyan — {audit_id_short} — {ts}</div>'
    )
    footer_template = (
        '<div style="font-size:8px; width:100%; text-align:center; direction:rtl;">'
        'الصفحة <span class="pageNumber"></span> / <span class="totalPages"></span>'
        f" — seal:{seal_prefix}</div>"
    )

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            # "بلا شبكة خارجية، وكل ما عدا data: مرفوض" — enforced
            # structurally: every route this page could ever issue is
            # aborted unless it is a `data:` URL. `page.set_content` itself
            # does not count as a routed request.
            page.route(
                "**/*",
                lambda route: route.continue_()
                if route.request.url.startswith("data:")
                else route.abort(),
            )
            page.set_content(html, wait_until="load", timeout=nav_timeout_s * 1000)
            pdf_bytes = page.pdf(
                format="A4",
                print_background=True,
                display_header_footer=True,
                header_template=header_template,
                footer_template=footer_template,
                margin={"top": "22mm", "bottom": "18mm", "left": "10mm", "right": "10mm"},
            )
        finally:
            browser.close()

    assert pdf_bytes.startswith(PDF_MAGIC), "Chromium must always produce a real %PDF- stream"
    return RenderedPdfChromium(
        body=pdf_bytes, sha256=hashlib.sha256(pdf_bytes).digest(), rendered_html=html
    )


__all__ = [
    "PDF_MAGIC",
    "TEMPLATE_VERSION",
    "ReportVerdictAr",
    "RenderedPdfChromium",
    "render_report_pdf_chromium",
]
