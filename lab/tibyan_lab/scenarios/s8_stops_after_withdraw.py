"""السيناريو 8 — «يتوقف بعد السحب» (Analysis 5 §6.15.3 #8، مُعلَّم R3 في
النص المصدر نفسه): الحكم **المثالي** الوارد في التحليل هو `consistent`
للمحمول `P.STOPS_AFTER_WITHDRAW` بشرط جلستين لحالة السحب.

**لماذا لا يُنتج هذا السيناريو حكماً فعلياً اليوم:** `P.STOPS_AFTER_WITHDRAW`
هو أحد الأكواد الستة التي لم تُبذر بعد في `ref.predicate_specs`
(`doc/OPEN_QUESTIONS.md#14`)، و`tibyan.domain.predicates.evaluate_predicate`
يرفض صراحةً تقييم أي محمول بلا صف مواصفة (`PredicateNotSpecifiedError`) —
هذا هو السلوك الصحيح المقصود (إغلاق آمن G1/G5)، لا عطلاً. **بناء حقيقة
مرجعية `consistent` هنا كان سيكون اختراعاً** (CLAUDE.md: "ما لا يذكره
التحليل لا يُخترع")، لأن القاعدة الحتمية التي تنتجها (`required_level`،
`states_rule`) غير موجودة في أي ملف تحليل مقروء بعد.

**الحقيقة المرجعية الصادقة الوحيدة الممكنة اليوم:** هذا الادعاء **غير قابل
للتقييم** بالقواعد الحالية، ويجب أن يفشل بوضوح (`PredicateNotSpecifiedError`)
بدل أن يُخرج أي حكم من الستة. تغطية هذا السيناريو الكاملة (الحكم `consistent`
الفعلي) تبقى مؤجَّلة حتى يُستكمَل `doc/spec/predicate-assignment.md`
(B4/B3's الفجوة الموروثة #14) بصف مواصفة فعلي لهذا المحمول — لا قبل ذلك.
"""

from __future__ import annotations

from tibyan.domain.predicates import Phenomenon, evaluate_predicate
from tibyan_lab.scenario import ExpectedOutcome, LabClaim, Scenario
from tibyan_lab.site_config import CmpStyle, PolicyVariant, SiteConfig

PREDICATE_ID = "P.STOPS_AFTER_WITHDRAW"
CONDITION_TYPE = "CONSENT_REQUIRED"
CLAIM_ID = "s8-stops-after-withdraw"

SITE_CONFIG = SiteConfig(
    site_id="s8-stops-after-withdraw",
    fires_pixel_before_consent=False,
    honors_reject=True,
    third_party_domains=("analytics.lab",),
    policy_variant=PolicyVariant.PLAIN_MSA,
    cmp_style=CmpStyle.SIMPLE_ACCEPT_REJECT,
    title_ar="موقع مختبر — يتوقف بعد السحب (R3، غير قابل للتقييم اليوم)",
)

CLAIM = LabClaim(
    claim_id=CLAIM_ID,
    quote_text_ar="إن سحبت موافقتك لاحقاً، نتوقف فوراً عن إرسال معرّفاتك لأي جهة خارجية.",
    predicate_id=PREDICATE_ID,
    polarity="negative",
    modality="COMMITMENT",
    condition_type=CONDITION_TYPE,
    actions=("SHARE",),
    data_categories=("ID.COOKIE",),
    recipient_type="THIRD_PARTY_GENERIC",
    notes_ar=(
        "P.STOPS_AFTER_WITHDRAW بلا صف ref.predicate_specs بعد — يُرفض التقييم صراحة."
    ),
)


def _withdraw_sessions() -> list[Phenomenon]:
    return [
        Phenomenon(
            consent_state="after_withdraw",
            session_id=f"withdraw#{i + 1}",
            matches_recipient=False,
            entity_confidence="documented",
            evidence_level=0,
            decision_verified=True,
        )
        for i in range(2)
    ]


def _attempt_evaluation() -> None:
    """يُستدعى من الهرنس — متوقَّع أن يرفع `PredicateNotSpecifiedError` دائماً
    بالقواعد الحالية، لا أن يُرجع شيئاً."""
    evaluate_predicate(
        PREDICATE_ID,
        polarity=CLAIM.polarity,
        condition_type=CONDITION_TYPE,
        required_level=None,
        states_rule=("after_withdraw",),
        phenomena=_withdraw_sessions(),
    )


def build_facts() -> dict[str, object]:
    return {CLAIM_ID: _attempt_evaluation}


EXPECTED = {
    CLAIM_ID: ExpectedOutcome(
        kind="raises",
        exception_type="PredicateNotSpecifiedError",
        reason_ar=(
            "P.STOPS_AFTER_WITHDRAW بلا صف ref.predicate_specs (doc/OPEN_QUESTIONS.md#14) — "
            "الحكم المثالي consistent (Analysis 5 §6.15.3 #8) غير قابل للبناء اليوم بلا اختراع."
        ),
    ),
}

SCENARIO = Scenario(
    scenario_id="s8_stops_after_withdraw",
    title_ar="يتوقف بعد السحب (غير قابل للتقييم اليوم)",
    description_ar=(
        "السيناريو الثامن من Analysis 5 §6.15.3، مُعلَّم R3 في النص المصدر نفسه. "
        "محموله P.STOPS_AFTER_WITHDRAW غير مُخصَّص بعد في ref.predicate_specs — "
        "الحقيقة المرجعية الصادقة الوحيدة اليوم هي الرفض الصريح، لا حكم consistent مُخترَع."
    ),
    site_config=SITE_CONFIG,
    claims=(CLAIM,),
    build_facts=build_facts,
    expected=EXPECTED,
    manifest_notes_ar=(
        "تغطية هذا السيناريو الكاملة مؤجَّلة حتى يُستكمَل doc/spec/predicate-assignment.md.",
    ),
)
