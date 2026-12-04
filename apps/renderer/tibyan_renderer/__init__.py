"""توليد PDF عبر Chromium (التصميم الإنتاجي النهائي، غير متاح بيئياً بعد —
`doc/OPEN_QUESTIONS.md#33`/`#48`). B12b: `render.py` يضيف مُصيِّراً حقيقياً
أدنى (`fpdf2`، بلا متصفح) لإغلاق `doc/OPEN_QUESTIONS.md#36` جزئياً —
انظر docstring الوحدة نفسها للحدود المُفصَح عنها صراحة.
"""

from tibyan_renderer.render import RenderedPdf, RReportView, render_report_pdf
from tibyan_renderer.stub import renderer_identity

__all__ = ["RenderedPdf", "RReportView", "render_report_pdf", "renderer_identity"]
