"""السيناريو 6 — «تناقضات داخلية» (Analysis 5 §6.15.3 #6): الحكم المتوقَّع
`ambiguous_disclosure` بأساس `AB.INTERNAL_CONTRADICTION`.

ادعاءان متعارضان في الوثيقة نفسها: ادعاء إيجابي "نستخدم كوكيز تحليلية"
وادعاء سلبي مطلق في فقرة أخرى "لا نستخدم أي نوع من الكوكيز إطلاقاً". كشف
هذا التناقض نفسه عمل E1 (غير مبني بعد)؛ هنا `internal_contradiction=True`
حقيقة مُعطاة صراحة للبوابة (بالضبط كما توثّق `FwdFacts.internal_contradiction`
أنها "ادعاء طرفٌ في تناقض داخلي موثّق الطرفين" — مُدخَل مُسجَّل مسبقاً، لا
شيء تحسبه `decide_forward` بنفسها)، والسلوك المرصود فعلياً (عبر
`evaluate_predicate` الحقيقية) يوافق الادعاء الإيجابي (`COVERED_BY`)، تماماً
كما يتطلب الفرع الذي يختبره هذا السيناريو في `_agreement`.
"""

from __future__ import annotations

from tibyan.domain.gates import ExceptionSweep, FwdFacts
from tibyan.domain.predicates import Phenomenon, count_runs_reproduced, evaluate_predicate
from tibyan.domain.verifiability import classify_verifiability
from tibyan_lab.predicate_specs import required_level_for
from tibyan_lab.scenario import ExpectedOutcome, LabClaim, Scenario
from tibyan_lab.site_config import CmpStyle, PolicyVariant, SiteConfig

PREDICATE_ID = "P.COOKIE_CATEGORY_DISCLOSED"
CONDITION_TYPE = "NONE"
CLAIM_ID = "s6-internal-contradiction"

SITE_CONFIG = SiteConfig(
    site_id="s6-internal-contradiction",
    fires_pixel_before_consent=False,
    honors_reject=True,
    third_party_domains=("analytics.lab",),
    policy_variant=PolicyVariant.VERBOSE_MSA,
    cmp_style=CmpStyle.SIMPLE_ACCEPT_REJECT,
    title_ar="موقع مختبر — تناقضات داخلية",
)

CLAIM = LabClaim(
    claim_id=CLAIM_ID,
    quote_text_ar="نستخدم كوكيز تحليلية لفهم استخدامك للموقع وتحسين خدماتنا.",
    predicate_id=PREDICATE_ID,
    polarity="affirmative",
    modality="PRACTICE",
    condition_type=CONDITION_TYPE,
    actions=("COLLECT", "USE"),
    data_categories=("ID.COOKIE",),
    recipient_type="ANALYTICS_PROVIDER",
    notes_ar=(
        "يتناقض هذا الادعاء مع فقرة أخرى في الوثيقة نفسها: "
        "\"لا نستخدم أي نوع من الكوكيز إطلاقاً\" (INTERNAL_CONTRADICTION)."
    ),
)


def _sessions() -> list[Phenomenon]:
    return [
        Phenomenon(
            consent_state="after_accept",
            session_id=f"after_accept#{i + 1}",
            matches_recipient=True,
            entity_confidence="documented",
            evidence_level=1,
            decision_verified=True,
        )
        for i in range(2)
    ]


def _build_claim_facts() -> FwdFacts:
    phenomena = _sessions()
    outcome = evaluate_predicate(
        PREDICATE_ID,
        polarity=CLAIM.polarity,
        condition_type=CONDITION_TYPE,
        required_level=required_level_for(PREDICATE_ID),
        states_rule=("after_accept",),
        phenomena=phenomena,
    )
    assert outcome.relation == "COVERED_BY", outcome
    verifiability = classify_verifiability(
        modality=CLAIM.modality,
        condition_type=CLAIM.condition_type,
        actions=CLAIM.actions,
        data_categories=CLAIM.data_categories,
        predicate_id=CLAIM.predicate_id,
    )
    runs = count_runs_reproduced(phenomena, consent_state="after_accept")
    return FwdFacts(
        verifiability=verifiability,
        predicate_id=PREDICATE_ID,
        polarity=CLAIM.polarity,
        relation=outcome.relation,
        quote_verified=True,
        quote_method="exact",
        required_level=required_level_for(PREDICATE_ID),
        max_level=1,
        entity_conf="documented",
        condition_satisfied=True,
        exceptions=ExceptionSweep(ruled_out=True),
        runs_reproduced=runs,
        purpose_bound=False,
        purpose_attr=None,
        defeating_vagueness=False,
        # الحقيقة المُعطاة صراحة التي يختبرها هذا السيناريو:
        internal_contradiction=True,
        states_complete=True,
        min_state_runs=runs,
    )


def build_facts() -> dict[str, object]:
    return {CLAIM_ID: _build_claim_facts}


EXPECTED = {
    CLAIM_ID: ExpectedOutcome(
        kind="verdict",
        verdict="ambiguous_disclosure",
        unmet=(),
        ambiguity_basis=("AB.INTERNAL_CONTRADICTION",),
        reason_ar="السلوك يوافق الادعاء الإيجابي (COVERED_BY)، لكن تناقضاً داخلياً يمنع الاتساق.",
    ),
}

SCENARIO = Scenario(
    scenario_id="s6_internal_contradiction",
    title_ar="تناقضات داخلية",
    description_ar=(
        "ادعاءان متناقضان في الوثيقة نفسها حول استخدام الكوكيز — "
        "ambiguous_disclosure بأساس AB.INTERNAL_CONTRADICTION رغم اتفاق السلوك مع أحد الادعاءين."
    ),
    site_config=SITE_CONFIG,
    claims=(CLAIM,),
    build_facts=build_facts,
    expected=EXPECTED,
)
