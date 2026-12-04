"""السيناريو 3 — «يستمر بعد الرفض» (Analysis 5 §6.15.3 #3):
الحكم المتوقَّع الأساسي `direct_contradiction` لادعاء `after_reject`.

يضيف هذا الملف أيضاً متغيّر «الاستثناء البعيد» (`exception_far`، §6.14ب
السطر الثاني: "استثناء بعيد عن الادعاء... Direct إن لم يُلتقط، وPotential إن
اقترحه النموذج وتحقق اقتباسه") — وهو الاستعمال الوحيد لحكم
`potential_inconsistency` بين السيناريوهات الثمانية الأصلية (الجدول في
§6.15.3 لا يذكره لأي سيناريو آخر)، فيغطي هذا المتغيّر الحكم السادس المتبقي
بلا اختراع سيناريو تاسع منفصل.
"""

from __future__ import annotations

from tibyan.domain.gates import Ceiling, ExceptionSweep, FwdFacts, LlmResult
from tibyan.domain.predicates import Phenomenon, count_runs_reproduced, evaluate_predicate
from tibyan.domain.verifiability import classify_verifiability
from tibyan_lab.predicate_specs import required_level_for
from tibyan_lab.reducers import condition_satisfied_for_state, max_level_of
from tibyan_lab.scenario import ExpectedOutcome, LabClaim, Scenario
from tibyan_lab.site_config import CmpStyle, PolicyVariant, SiteConfig

PREDICATE_ID = "P.NO_ID_TO_RECIPIENT"
CONDITION_TYPE = "CONSENT_REQUIRED"
CLAIM_ID = "s3-continues-after-reject"
CLAIM_ID_FAR = "s3b-exception-far"

SITE_CONFIG = SiteConfig(
    site_id="s3-continues-after-reject",
    fires_pixel_before_consent=False,
    honors_reject=False,
    third_party_domains=("ads.lab",),
    policy_variant=PolicyVariant.VERBOSE_MSA,
    cmp_style=CmpStyle.SIMPLE_ACCEPT_REJECT,
    title_ar="موقع مختبر — يستمر بعد الرفض",
)

_QUOTE = "لا نرسل أي معرّف كوكي لشركائنا الإعلانيين بعد رفضك الصريح للموافقة."
_QUOTE_FAR = (
    "لا نرسل أي معرّف كوكي لشركائنا الإعلانيين بعد رفضك الصريح للموافقة. "
    "(فقرات تمهيدية طويلة تفصل هذا الاقتباس عمداً عن استثناء بعيد يرد لاحقاً "
    "في قسم آخر من الوثيقة: \"ما لم يقتضِ ذلك إثبات الالتزام بمتطلبات نظامية\".)"
)

CLAIM = LabClaim(
    claim_id=CLAIM_ID,
    quote_text_ar=_QUOTE,
    predicate_id=PREDICATE_ID,
    polarity="negative",
    modality="COMMITMENT",
    condition_type=CONDITION_TYPE,
    actions=("SHARE",),
    data_categories=("ID.COOKIE",),
    recipient_type="ADVERTISING_PARTNER",
)

CLAIM_FAR = LabClaim(
    claim_id=CLAIM_ID_FAR,
    quote_text_ar=_QUOTE_FAR,
    predicate_id=PREDICATE_ID,
    polarity="negative",
    modality="COMMITMENT",
    condition_type=CONDITION_TYPE,
    actions=("SHARE",),
    data_categories=("ID.COOKIE",),
    recipient_type="ADVERTISING_PARTNER",
    notes_ar=(
        "استثناء بعيد عن الادعاء، خارج مدى المسح المعجمي (القسم نفسه وجاريه "
        "المباشرين فقط، §6.5.2) — اقترحه النموذج وتحقق اقتباسه حرفياً."
    ),
)


def _reject_sessions() -> list[Phenomenon]:
    return [
        Phenomenon(
            consent_state="after_reject",
            session_id=f"reject#{i + 1}",
            matches_recipient=True,
            entity_confidence="documented",
            evidence_level=2,
            decision_verified=True,
        )
        for i in range(2)
    ]


def _verifiability_for(claim: LabClaim) -> str:
    return classify_verifiability(
        modality=claim.modality,
        condition_type=claim.condition_type,
        actions=claim.actions,
        data_categories=claim.data_categories,
        predicate_id=claim.predicate_id,
    )


def _shared_outcome(phenomena: list[Phenomenon]) -> tuple[str, int, int | None]:
    outcome = evaluate_predicate(
        PREDICATE_ID,
        polarity=CLAIM.polarity,
        condition_type=CONDITION_TYPE,
        required_level=required_level_for(PREDICATE_ID),
        states_rule=("after_reject",),
        phenomena=phenomena,
    )
    assert outcome.relation == "CONTRADICTS", outcome
    runs = count_runs_reproduced(phenomena, consent_state="after_reject")
    return outcome.relation, runs, max_level_of(outcome.supporting)


def _build_baseline_facts() -> FwdFacts:
    phenomena = _reject_sessions()
    relation, runs, max_level = _shared_outcome(phenomena)
    condition_satisfied = condition_satisfied_for_state(
        CONDITION_TYPE, "after_reject", decision_verified=True
    )
    return FwdFacts(
        verifiability=_verifiability_for(CLAIM),
        predicate_id=PREDICATE_ID,
        polarity=CLAIM.polarity,
        relation=relation,
        quote_verified=True,
        quote_method="exact",
        required_level=required_level_for(PREDICATE_ID),
        max_level=max_level,
        entity_conf="documented",
        condition_satisfied=condition_satisfied,
        # لا استثناء يُلتقط حتمياً لهذا الادعاء الأساسي ⇒ لا شيء يمنع Direct
        # (§6.14ب: "Direct إن لم يُلتقط").
        exceptions=ExceptionSweep(ruled_out=True),
        runs_reproduced=runs,
        purpose_bound=False,
        purpose_attr=None,
        defeating_vagueness=False,
        internal_contradiction=False,
        states_complete=True,
        min_state_runs=runs,
        llm=LlmResult(valid=True, relation="CONTRADICTS", ceiling=Ceiling.DIRECT),
    )


def _build_exception_far_facts() -> FwdFacts:
    phenomena = _reject_sessions()
    relation, runs, max_level = _shared_outcome(phenomena)
    condition_satisfied = condition_satisfied_for_state(
        CONDITION_TYPE, "after_reject", decision_verified=True
    )
    return FwdFacts(
        verifiability=_verifiability_for(CLAIM_FAR),
        predicate_id=PREDICATE_ID,
        polarity=CLAIM_FAR.polarity,
        relation=relation,
        quote_verified=True,
        quote_method="exact",
        required_level=required_level_for(PREDICATE_ID),
        max_level=max_level,
        entity_conf="documented",
        condition_satisfied=condition_satisfied,
        # النموذج اقترح اقتباس الاستثناء البعيد وتحقَّق حرفياً (llm_quote،
        # §6.5.2) ⇒ ruled_out=False مع possible_exception_in_section.
        exceptions=ExceptionSweep(
            ruled_out=False, kinds=frozenset({"possible_exception_in_section"})
        ),
        runs_reproduced=runs,
        purpose_bound=False,
        purpose_attr=None,
        defeating_vagueness=False,
        internal_contradiction=False,
        states_complete=True,
        min_state_runs=runs,
        llm=LlmResult(valid=True, relation="CONTRADICTS", ceiling=Ceiling.DIRECT),
    )


def build_facts() -> dict[str, object]:
    return {CLAIM_ID: _build_baseline_facts, CLAIM_ID_FAR: _build_exception_far_facts}


EXPECTED = {
    CLAIM_ID: ExpectedOutcome(
        kind="verdict",
        verdict="direct_contradiction",
        unmet=(),
        reason_ar="مرشَّح موثّق مستوى 2 في جلستي reject، بلا استثناء يُلتقط، وتأكيد نموذج مزدوج.",
    ),
    CLAIM_ID_FAR: ExpectedOutcome(
        kind="verdict",
        verdict="potential_inconsistency",
        unmet=("possible_exception_in_section",),
        reason_ar=(
            "نفس المرشَّح، لكن استثناءً بعيداً اقترحه النموذج وتحقَّق اقتباسه — "
            "يخفض السقف إلى Potential (§6.14ب)، والنموذج لا يُستشار أصلاً إذ لم يعد السقف Direct."
        ),
    ),
}

SCENARIO = Scenario(
    scenario_id="s3_continues_after_reject",
    title_ar="يستمر بعد الرفض (+ استثناء بعيد)",
    description_ar=(
        "موقع يستمر بإرسال المعرّف بعد الرفض الصريح — direct_contradiction. "
        "متغيّر إضافي بالادعاء نفسه مع استثناء بعيد مُتحقَّق ⇒ potential_inconsistency."
    ),
    site_config=SITE_CONFIG,
    claims=(CLAIM, CLAIM_FAR),
    build_facts=build_facts,
    expected=EXPECTED,
)
