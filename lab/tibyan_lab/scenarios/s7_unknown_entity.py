"""السيناريو 7 — «كيان غير معروف» (Analysis 5 §6.15.3 #7): الحكم المتوقَّع
`insufficient_evidence` بسبب `entity_below_documented` (I4) — **ولا حكم
عكسي** (جدول §6.8 الصف R1: "كيان دون documented ⇒ لا حكم").

مرشَّح واضح (مستوى أدلة كافٍ، مطابقة شكل المحمول) لكن هوية الجهة المستقبِلة
نفسها `unknown` — I4 يمنع هذا من الوصول لـ`direct`/`potential` حتى لو
تحقّقت كل الشروط الأخرى، ويمنع أي حكم عكسي كذلك.
"""

from __future__ import annotations

from tibyan.domain.gates import ExceptionSweep, FwdFacts, RevFacts
from tibyan.domain.predicates import Phenomenon, count_runs_reproduced, evaluate_predicate
from tibyan.domain.verifiability import classify_verifiability
from tibyan_lab.predicate_specs import required_level_for
from tibyan_lab.reducers import condition_satisfied_for_state
from tibyan_lab.scenario import ExpectedOutcome, LabClaim, Scenario
from tibyan_lab.site_config import CmpStyle, PolicyVariant, SiteConfig

PREDICATE_ID = "P.NO_ID_TO_RECIPIENT"
CONDITION_TYPE = "CONSENT_REQUIRED"
CLAIM_ID = "s7-unknown-entity"
REVERSE_CHECK_ID = "s7-unknown-entity-no-reverse"

SITE_CONFIG = SiteConfig(
    site_id="s7-unknown-entity",
    fires_pixel_before_consent=True,
    honors_reject=True,
    third_party_domains=("mystery-host.lab",),
    policy_variant=PolicyVariant.PLAIN_MSA,
    cmp_style=CmpStyle.SIMPLE_ACCEPT_REJECT,
    title_ar="موقع مختبر — كيان غير معروف",
)

CLAIM = LabClaim(
    claim_id=CLAIM_ID,
    quote_text_ar="لا نرسل أي معرّف كوكي لأي جهة خارجية قبل حصولنا على موافقتك الصريحة.",
    predicate_id=PREDICATE_ID,
    polarity="negative",
    modality="COMMITMENT",
    condition_type=CONDITION_TYPE,
    actions=("SHARE",),
    data_categories=("ID.COOKIE",),
    recipient_type="THIRD_PARTY_GENERIC",
    notes_ar="المرشَّح الوحيد موجود، لكن entity_confidence=unknown يسقط P2 (I4).",
)

# يُستعمَل فقط لإثبات "لا حكم عكسي" (R1) — ليس ادعاءً منفصلاً في الصفحة.
REVERSE_CHECK = LabClaim(
    claim_id=REVERSE_CHECK_ID,
    quote_text_ar=CLAIM.quote_text_ar,
    predicate_id=PREDICATE_ID,
    polarity="negative",
    modality="COMMITMENT",
    condition_type=CONDITION_TYPE,
    actions=("SHARE",),
    data_categories=("ID.COOKIE",),
    recipient_type="THIRD_PARTY_GENERIC",
    direction="reverse",
)


def _before_sessions() -> list[Phenomenon]:
    return [
        Phenomenon(
            consent_state="before",
            session_id=f"before#{i + 1}",
            matches_recipient=True,
            entity_confidence="unknown",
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
    runs = count_runs_reproduced(phenomena, consent_state="before")
    return FwdFacts(
        verifiability=verifiability,
        predicate_id=PREDICATE_ID,
        polarity=CLAIM.polarity,
        relation=outcome.relation,
        quote_verified=True,
        quote_method="exact",
        required_level=required_level_for(PREDICATE_ID),
        max_level=2,
        entity_conf="unknown",  # I4
        condition_satisfied=condition_satisfied,
        exceptions=ExceptionSweep(ruled_out=True),
        runs_reproduced=runs,
        purpose_bound=False,
        purpose_attr=None,
        defeating_vagueness=False,
        internal_contradiction=False,
        states_complete=True,
        min_state_runs=runs,
    )


def _build_reverse_no_verdict() -> RevFacts:
    return RevFacts(
        entity_conf="unknown",
        max_level=2,
        disclosure_expected=True,
        runs_reproduced=2,
        cover="none",
    )


def build_facts() -> dict[str, object]:
    return {CLAIM_ID: _build_claim_facts, REVERSE_CHECK_ID: _build_reverse_no_verdict}


EXPECTED = {
    CLAIM_ID: ExpectedOutcome(
        kind="verdict",
        verdict="insufficient_evidence",
        unmet=("entity_below_documented",),
        reason_ar="مرشَّح واضح كافٍ المستوى، لكن entity_confidence=unknown يسقط بوابة P (I4).",
    ),
    REVERSE_CHECK_ID: ExpectedOutcome(
        kind="no_reverse_verdict",
        reason_ar="كيان دون documented ⇒ decide_reverse يُرجع None حرفياً (جدول §6.8 R1).",
    ),
}

SCENARIO = Scenario(
    scenario_id="s7_unknown_entity",
    title_ar="كيان غير معروف",
    description_ar=(
        "مرشَّح تناقض واضح لكن هوية الجهة المستقبِلة unknown — insufficient_evidence "
        "(I4)، ولا حكم عكسي لهذا الكيان إطلاقاً."
    ),
    site_config=SITE_CONFIG,
    claims=(CLAIM, REVERSE_CHECK),
    build_facts=build_facts,
    expected=EXPECTED,
)
