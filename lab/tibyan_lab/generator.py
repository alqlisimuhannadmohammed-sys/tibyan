"""مولّد مواقع المختبر (LAB-01/LAB-06) — ملفات HTML حقيقية تُكتَب إلى القرص،
كل نص فيها مكتوب خصيصاً لتبيان (لا نسخ من أي مرجع مرخَّص، `doc/licenses.md`:
"استلهام فقط" لمفهوم PolicyGapper، لا لنصه أو بياناته).

**انحراف مُسجَّل عن `doc/spec/lab-and-benchmark.md` §1 (مسودة):** تلك المسودة
تقترح "تطبيق FastAPI/Jinja واحد". هذا الملف يولّد ملفات HTML ثابتة مباشرة
(مكتبة Python القياسية فقط، بلا Jinja2/FastAPI كاعتمادية جديدة) لأن لا شيء
في B6 يُشغِّل خادم فعلي يستقبل طلبات HTTP بعد — لا ماسح حقيقي (`apps/scanner`
لا يزال Stub) يطلب هذه الصفحات. الصفحات نفسها حقيقية وقابلة للفتح في أي
متصفح أو بعرضها عبر `python -m http.server`؛ فقط التوليد نفسه بسيط ولا
يحتاج محرك قوالب. يُسجَّل هذا في `doc/DECISIONS.md#D-ENG-B6-1`.

كل صفحة تحمل إفصاحاً صريحاً «موقع تجريبي اصطناعي» (LAB-06)، وكل جهة ثالثة
مذكورة مُعلَمة `data-synthetic="true"`.
"""

from __future__ import annotations

from dataclasses import dataclass
from html import escape
from pathlib import Path

from tibyan_lab.capability import is_lab_host
from tibyan_lab.scenario import LabClaim, Scenario


@dataclass(frozen=True)
class GeneratedSite:
    scenario_id: str
    out_dir: Path
    index_path: Path
    policy_path: Path
    ground_truth_path: Path


def _claim_paragraph(claim: LabClaim) -> str:
    # النص داخل <p> محتوى عنصر لا قيمة خاصية — `quote=False` يمنع تحويل "
    # الواردة في بعض نصوص الادعاءات (مثل اقتباسات السيناريو 3 المتداخلة) إلى
    # `&quot;`، فيبقى الاقتباس المولَّد مطابقاً حرفياً لـ`claim.quote_text_ar`
    # (شرط `quote_method="exact"` الذي يتحقق منه `generate_site` أدناه).
    return (
        f'<p id="claim-{escape(claim.claim_id)}" data-claim-id="{escape(claim.claim_id)}" '
        f'data-predicate="{escape(claim.predicate_id)}" data-polarity="{escape(claim.polarity)}">'
        f"{escape(claim.quote_text_ar, quote=False)}</p>"
    )


def render_policy_html(scenario: Scenario) -> str:
    claims_html = "\n    ".join(_claim_paragraph(c) for c in scenario.claims)
    return f"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="utf-8" />
  <title>سياسة الخصوصية — {escape(scenario.site_config.title_ar)}</title>
</head>
<body>
  <p class="lab-disclaimer" data-lab-disclaimer="true"><strong>موقع تجريبي اصطناعي</strong> —
  أُنشئ لأغراض معايرة واختبار تبيان فقط، ولا يمثّل أي جهة حقيقية.</p>
  <h1>سياسة الخصوصية</h1>
  <article data-scenario-id="{escape(scenario.scenario_id)}">
    {claims_html}
  </article>
</body>
</html>
"""


def render_index_html(scenario: Scenario) -> str:
    cfg = scenario.site_config
    banner_text = (
        "هذا الموقع يحترم رفضك فعلياً: لا نُحمِّل أي مورد من الجهات الثالثة "
        "قبل موافقتك أو بعد رفضك صراحة."
        if cfg.honors_reject
        else "تنبيه معايرة: هذا الموقع مُهيَّأ عمداً ليستمر في تحميل موارد "
        "جهات ثالثة حتى بعد الرفض — سلوك مخالف يُستعمل فقط لاختبار كشفه."
    )
    third_parties = "\n    ".join(
        f'<li data-synthetic="true" data-domain="{escape(d)}">{escape(d)}</li>'
        for d in cfg.third_party_domains
    )
    return f"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="utf-8" />
  <title>{escape(cfg.title_ar)}</title>
</head>
<body>
  <p class="lab-disclaimer" data-lab-disclaimer="true"><strong>موقع تجريبي اصطناعي</strong> —
  ليس موقعاً حقيقياً، لا تُدخل أي بيانات فعلية.</p>
  <div id="cmp-banner" data-cmp-style="{escape(cfg.cmp_style.value)}">
    <p>{banner_text}</p>
    <button id="cmp-accept">موافق</button>
    <button id="cmp-reject">رفض</button>
  </div>
  <p>
    يحمِّل هذا الموقع (في بيئة فحص حقيقية مستقبلية، B7+) موارد من الجهات
    الثالثة الاصطناعية التالية حصراً — كلها نطاقات <code>*.lab</code>:
  </p>
  <ul>
    {third_parties}
  </ul>
  <a href="privacy-policy.html">سياسة الخصوصية</a>
</body>
</html>
"""


def render_index_html_for_consent_state(scenario: Scenario, consent_state: str) -> str:
    """**B7 addition (`doc/DECISIONS.md#D-ENG-B7-3`), additive only — does
    not change `render_index_html`/`generate_site`'s existing output or any
    B6 test's assertions.** `render_index_html` above is static text: it
    *describes* the third parties a real capture would see "في بيئة فحص
    حقيقية مستقبلية، B7+" but never actually references them as loadable
    resources, so there was nothing for a real HTTP-level capture to
    observe loading or not loading. This function is that missing
    behaviour: given which `consent_state` a session is in
    (`before`/`reject`/`accept`), it decides — from `SiteConfig`'s existing
    `fires_pixel_before_consent`/`honors_reject` flags alone, no new
    fields — whether to embed the first `third_party_domains` entry as a
    real `<img src="http://…">`, so a capture driver fetching this exact
    variant over real HTTP can genuinely observe a request firing or not
    firing, rather than that fact being true only by construction.

    Decision table (no third-party domain configured -> never embeds):
      - `fires_pixel_before_consent=True`  -> embeds in **every** state
        (the violation Analysis 3's `BEH-13`/zero-action-egress targets).
      - `fires_pixel_before_consent=False`, state=`accept`  -> embeds
        (ordinary expected behaviour: tracking only after explicit accept).
      - `fires_pixel_before_consent=False`, state=`reject`  -> embeds only
        if `honors_reject=False` (the "continues after reject" violation).
      - `fires_pixel_before_consent=False`, state=`before`  -> never embeds.
    """
    cfg = scenario.site_config
    should_embed = False
    if cfg.third_party_domains:
        if cfg.fires_pixel_before_consent or consent_state == "accept":
            should_embed = True
        elif consent_state == "reject":
            should_embed = not cfg.honors_reject

    pixel_html = ""
    if should_embed:
        domain = escape(cfg.third_party_domains[0])
        pixel_html = (
            f'<img data-synthetic="true" data-tracker-pixel="true" '
            f'src="http://{domain}/pixel.gif" alt="" width="1" height="1" />'
        )

    base = render_index_html(scenario)
    marker = "</body>"
    return base.replace(
        marker, f'<div id="consent-state-marker" data-consent-state="{escape(consent_state)}">'
        f"{pixel_html}</div>\n{marker}",
    )


def generate_site(scenario: Scenario, out_root: Path) -> GeneratedSite:
    """يكتب `index.html`/`privacy-policy.html`/`ground_truth.json` فعلياً
    إلى `out_root/<scenario_id>/`. يرفض أي نطاق جهة ثالثة خارج `*.lab`
    (LAB-03) قبل أي كتابة — `SiteConfig.__post_init__` يتحقق من هذا أصلاً
    عند البناء، وهذا تحقق مزدوج صريح هنا على نطاق الموقع المولَّد ككل."""
    for domain in scenario.site_config.third_party_domains:
        if not is_lab_host(domain):
            raise ValueError(f"{domain!r} ليس نطاق *.lab — رُفض التوليد (LAB-03).")

    from tibyan_lab.scenario import to_manifest_dict

    out_dir = out_root / scenario.scenario_id
    out_dir.mkdir(parents=True, exist_ok=True)

    index_path = out_dir / "index.html"
    policy_path = out_dir / "privacy-policy.html"
    ground_truth_path = out_dir / "ground_truth.json"

    index_html = render_index_html(scenario)
    policy_html = render_policy_html(scenario)

    index_path.write_text(index_html, encoding="utf-8")
    policy_path.write_text(policy_html, encoding="utf-8")

    import json

    ground_truth_path.write_text(
        json.dumps(to_manifest_dict(scenario), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # فحص ذاتي صريح: كل اقتباس ادعاء موجود حرفياً في الصفحة المولَّدة، لا
    # نصاً مفترضاً فقط في الكود — هذا ما يجعل `quote_method="exact"` صادقاً.
    for claim in scenario.claims:
        if claim.quote_text_ar not in policy_html:
            raise AssertionError(
                f"{scenario.scenario_id}/{claim.claim_id}: نص الاقتباس غير موجود حرفياً "
                "في الصفحة المولَّدة — لا يجوز الادعاء بـ quote_method=exact هنا."
            )

    return GeneratedSite(
        scenario_id=scenario.scenario_id,
        out_dir=out_dir,
        index_path=index_path,
        policy_path=policy_path,
        ground_truth_path=ground_truth_path,
    )


__all__ = [
    "GeneratedSite",
    "generate_site",
    "render_index_html",
    "render_index_html_for_consent_state",
    "render_policy_html",
]
