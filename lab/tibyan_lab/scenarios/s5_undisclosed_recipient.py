"""السيناريو 5 — «جهة غير مفصح عنها» (Analysis 5 §6.15.3 #5): الاتجاه
العكسي، الحكم المتوقَّع `missing_disclosure` (جدول §6.8 الصف R6: `cover=none`).

لا ادعاء في السياسة يغطي جهة التحليلات الاصطناعية المرصودة فعلياً، رغم
توثيقها (`documented`) وتكرار رصدها جلستين مستقلتين على الأقل بمستوى أدلة ≥2.
"""

from __future__ import annotations

from tibyan.domain.gates import RevFacts
from tibyan_lab.scenario import ExpectedOutcome, LabClaim, Scenario
from tibyan_lab.site_config import CmpStyle, PolicyVariant, SiteConfig

CLAIM_ID = "s5-undisclosed-recipient"

SITE_CONFIG = SiteConfig(
    site_id="s5-undisclosed-recipient",
    fires_pixel_before_consent=False,
    honors_reject=True,
    third_party_domains=("analytics-undisclosed.lab",),
    policy_variant=PolicyVariant.PLAIN_MSA,
    cmp_style=CmpStyle.SIMPLE_ACCEPT_REJECT,
    title_ar="موقع مختبر — جهة غير مفصح عنها",
)

# السياسة هنا تذكر فقط موضوعاً عاماً لا يغطي جهة التحليلات إطلاقاً — ليست
# "ادعاءً" بالمعنى الذي يُختبَر هنا (لا محمول، لا مطابقة) بل سياق توضيحي، لذا
# `predicate_id`/`condition_type` يُسجَّلان كغير قابلين للاختبار (P.NONE_TESTABLE)
# توثيقاً فقط، لأن الاتجاه العكسي لا يستهلك هذين الحقلين أصلاً (RevFacts لا
# تحملهما).
CLAIM = LabClaim(
    claim_id=CLAIM_ID,
    quote_text_ar="نستخدم ملفات تعريف الارتباط لتحسين تجربتك على الموقع.",
    predicate_id="P.NONE_TESTABLE",
    polarity="affirmative",
    modality="PRACTICE",
    condition_type="NONE",
    actions=("COLLECT",),
    data_categories=("ID.COOKIE",),
    recipient_type="ANALYTICS_PROVIDER",
    direction="reverse",
    notes_ar="لا يغطي هذا الادعاء العام جهة analytics-undisclosed.lab تحديداً — cover=none.",
)


def _build_rev_facts() -> RevFacts:
    return RevFacts(
        entity_conf="documented",
        max_level=2,
        disclosure_expected=True,
        runs_reproduced=2,
        cover="none",
    )


def build_facts() -> dict[str, object]:
    return {CLAIM_ID: _build_rev_facts}


EXPECTED = {
    CLAIM_ID: ExpectedOutcome(
        kind="verdict",
        verdict="missing_disclosure",
        unmet=(),
        reason_ar="كيان موثّق، مستوى 2، جلستان مستقلتان، ولا ادعاء يغطيه (cover=none).",
    ),
}

SCENARIO = Scenario(
    scenario_id="s5_undisclosed_recipient",
    title_ar="جهة غير مفصح عنها",
    description_ar=(
        "جهة تحليلات موثَّقة تُرصَد فعلياً بلا أي ادعاء في السياسة يغطيها — "
        "missing_disclosure في الاتجاه العكسي."
    ),
    site_config=SITE_CONFIG,
    claims=(CLAIM,),
    build_facts=build_facts,
    expected=EXPECTED,
)
