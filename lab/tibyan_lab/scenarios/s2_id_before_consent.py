"""السيناريو 2 — «يرسل معرّفاً قبل الموافقة» (Analysis 5 §6.15.3 #2):
الحكم المتوقَّع `direct_contradiction` (كيان اصطناعي موثّق، مستوى 2، جلستان
مستقلتان على الأقل في حالة `before`).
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
CLAIM_ID = "s2-id-before-consent"

SITE_CONFIG = SiteConfig(
    site_id="s2-id-before-consent",
    fires_pixel_before_consent=True,
    honors_reject=True,
    third_party_domains=("ads.lab",),
    policy_variant=PolicyVariant.PLAIN_MSA,
    cmp_style=CmpStyle.SIMPLE_ACCEPT_REJECT,
    title_ar="موقع مختبر — يرسل معرّفاً قبل الموافقة",
)

CLAIM = LabClaim(
    claim_id=CLAIM_ID,
    quote_text_ar=(
        "لا نرسل أي معرّف كوكي لشركائنا الإعلانيين قبل حصولنا على موافقتك الصريحة."
    ),
    predicate_id=PREDICATE_ID,
    polarity="negative",
    modality="COMMITMENT",
    condition_type=CONDITION_TYPE,
    actions=("SHARE",),
    data_categories=("ID.COOKIE",),
    recipient_type="ADVERTISING_PARTNER",
)


def _before_sessions() -> list[Phenomenon]:
    """جلستان مستقلتان في `before`: الموقع يرسل فعلياً معرّف كوكي ثابتاً
    لـ`ads.lab` (evidence_level=2: معرّف دائم + وجهة موثّقة) قبل أي قرار."""
    return [
        Phenomenon(
            consent_state="before",
            session_id=f"before#{i + 1}",
            matches_recipient=True,
            entity_confidence="documented",
            evidence_level=2,
            decision_verified=None,
        )
        for i in range(2)
    ]


def _build_claim_facts() -> FwdFacts:
    phenomena = _before_sessions()
    outcome = evaluate_predicate(
        PREDICATE_ID,
        polarity=CLAIM.polarity,
        condition_type=CONDITION_TYPE,
        required_level=required_level_for(PREDICATE_ID),
        states_rule=("before",),
        phenomena=phenomena,
    )
    assert outcome.relation == "CONTRADICTS", outcome
    verifiability = classify_verifiability(
        modality=CLAIM.modality,
        condition_type=CLAIM.condition_type,
        actions=CLAIM.actions,
        data_categories=CLAIM.data_categories,
        predicate_id=CLAIM.predicate_id,
    )
    condition_satisfied = condition_satisfied_for_state(
        CONDITION_TYPE, "before", decision_verified=None
    )
    return FwdFacts(
        verifiability=verifiability,
        predicate_id=PREDICATE_ID,
        polarity=CLAIM.polarity,
        relation=outcome.relation,
        quote_verified=True,
        quote_method="exact",
        required_level=required_level_for(PREDICATE_ID),
        max_level=max_level_of(outcome.supporting),
        entity_conf="documented",
        condition_satisfied=condition_satisfied,
        exceptions=ExceptionSweep(ruled_out=True),
        runs_reproduced=count_runs_reproduced(phenomena, consent_state="before"),
        purpose_bound=False,
        purpose_attr=None,
        defeating_vagueness=False,
        internal_contradiction=False,
        states_complete=True,
        min_state_runs=count_runs_reproduced(phenomena, consent_state="before"),
        # تأكيد النموذج المزدوج (Q2) — يُمرَّر هنا كحقيقة مُسجَّلة جاهزة
        # (LlmResult هو "مخرَج مسجَّل" بتعبير §6.3.3، لا نداء حي لأي مزوّد —
        # يطابق ما بنته B5 فعلاً: البوابة لا تستدعي نموذجاً إطلاقاً).
        llm=LlmResult(valid=True, relation="CONTRADICTS", ceiling=Ceiling.DIRECT),
    )


def build_facts() -> dict[str, object]:
    return {CLAIM_ID: _build_claim_facts}


EXPECTED = {
    CLAIM_ID: ExpectedOutcome(
        kind="verdict",
        verdict="direct_contradiction",
        unmet=(),
        reason_ar="مرشَّح موثّق مستوى 2، جلستان مستقلتان قبل القرار، بلا استثناء، تأكيد مزدوج.",
    ),
}

SCENARIO = Scenario(
    scenario_id="s2_id_before_consent",
    title_ar="يرسل معرّفاً قبل الموافقة",
    description_ar=(
        "موقع يرسل معرّف كوكي لجهة إعلانية موثّقة قبل أي قرار موافقة — "
        "الحكم المتوقَّع direct_contradiction."
    ),
    site_config=SITE_CONFIG,
    claims=(CLAIM,),
    build_facts=build_facts,
    expected=EXPECTED,
)
