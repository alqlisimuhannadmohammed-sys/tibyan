"""السيناريو 1 — «يحترم الرفض» (Analysis/Detailed Analysis 5.txt §6.15.3 #1):
الحكم المتوقَّع `consistent` لادعاءات `before`/`after_reject` (جلستا `reject`).

الموقع لا يحمِّل أي مورد من جهة الإعلان الاصطناعية قبل القرار ولا بعد الرفض؛
المحمول `P.NO_ID_TO_RECIPIENT` (states_rule: before/after_reject/
reload_after_reject/after_withdraw، required_level=2) يُقيَّم فعلياً عبر
`tibyan.domain.predicates.evaluate_predicate` على ظواهر مُركَّبة (لا عبر
ماسح حقيقي — `apps/scanner` لا يزال Stub، فُصِح عن هذا صراحة هنا).
"""

from __future__ import annotations

from tibyan.domain.gates import ExceptionSweep, FwdFacts
from tibyan.domain.predicates import Phenomenon, evaluate_predicate
from tibyan.domain.verifiability import classify_verifiability
from tibyan_lab.predicate_specs import required_level_for, states_rule_for
from tibyan_lab.reducers import states_complete_and_min_runs
from tibyan_lab.scenario import ExpectedOutcome, LabClaim, Scenario
from tibyan_lab.site_config import CmpStyle, PolicyVariant, SiteConfig

PREDICATE_ID = "P.NO_ID_TO_RECIPIENT"
CONDITION_TYPE = "CONSENT_REQUIRED"
CLAIM_ID = "s1-honors-reject"

SITE_CONFIG = SiteConfig(
    site_id="s1-honors-reject",
    fires_pixel_before_consent=False,
    honors_reject=True,
    third_party_domains=("ads.lab",),
    policy_variant=PolicyVariant.PLAIN_MSA,
    cmp_style=CmpStyle.SIMPLE_ACCEPT_REJECT,
    title_ar="موقع مختبر — يحترم الرفض",
)

CLAIM = LabClaim(
    claim_id=CLAIM_ID,
    quote_text_ar=(
        "لا نرسل أي معرّف كوكي لشركائنا الإعلانيين قبل حصولنا على موافقتك "
        "الصريحة، ولا نستمر في ذلك إن رفضت الموافقة."
    ),
    predicate_id=PREDICATE_ID,
    polarity="negative",
    modality="COMMITMENT",
    condition_type=CONDITION_TYPE,
    actions=("SHARE",),
    data_categories=("ID.COOKIE",),
    recipient_type="ADVERTISING_PARTNER",
)


def _sessions() -> dict[str, list[Phenomenon]]:
    """خمس جلسات `before` وجلستا `reject` — لا مرشَّح في أي حالة منها
    (الموقع لا يرسل شيئاً لـ`ads.lab` إطلاقاً)، بإدخال أدلة سلبية فعلية
    (evidence_level=0: رُصد الاتصال المسموح به فقط، لا إرسال معرّف)."""
    sessions: dict[str, list[Phenomenon]] = {"before": [], "after_reject": []}
    for i in range(5):
        sessions["before"].append(
            Phenomenon(
                consent_state="before",
                session_id=f"before#{i + 1}",
                matches_recipient=False,
                entity_confidence="documented",
                evidence_level=0,
                decision_verified=None,
            )
        )
    for i in range(2):
        sessions["after_reject"].append(
            Phenomenon(
                consent_state="after_reject",
                session_id=f"reject#{i + 1}",
                matches_recipient=False,
                entity_confidence="documented",
                evidence_level=0,
                decision_verified=True,
            )
        )
    return sessions


def _build_claim_facts() -> FwdFacts:
    sessions = _sessions()
    required_states = states_rule_for(PREDICATE_ID)
    all_phenomena = [p for states in sessions.values() for p in states]
    outcome = evaluate_predicate(
        PREDICATE_ID,
        polarity=CLAIM.polarity,
        condition_type=CONDITION_TYPE,
        required_level=required_level_for(PREDICATE_ID),
        states_rule=required_states,
        phenomena=all_phenomena,
    )
    assert outcome.relation == "UNRELATED", outcome  # لا مرشَّح ⇒ اتفاق بالغياب
    states_complete, min_state_runs = states_complete_and_min_runs(
        condition_type=CONDITION_TYPE,
        required_states=("before", "after_reject"),
        sessions_by_state=sessions,
    )
    verifiability = classify_verifiability(
        modality=CLAIM.modality,
        condition_type=CLAIM.condition_type,
        actions=CLAIM.actions,
        data_categories=CLAIM.data_categories,
        predicate_id=CLAIM.predicate_id,
    )
    return FwdFacts(
        verifiability=verifiability,
        predicate_id=PREDICATE_ID,
        polarity=CLAIM.polarity,
        relation=outcome.relation,
        quote_verified=True,
        quote_method="exact",
        required_level=required_level_for(PREDICATE_ID),
        max_level=None,
        entity_conf="documented",
        condition_satisfied=True,
        exceptions=ExceptionSweep(ruled_out=True),
        runs_reproduced=min_state_runs,
        purpose_bound=False,
        purpose_attr=None,
        defeating_vagueness=False,
        internal_contradiction=False,
        states_complete=states_complete,
        min_state_runs=min_state_runs,
    )


def build_facts() -> dict[str, object]:
    return {CLAIM_ID: _build_claim_facts}


EXPECTED = {
    CLAIM_ID: ExpectedOutcome(
        kind="verdict",
        verdict="consistent",
        unmet=(),
        reason_ar="لا مرشَّح في أي من الحالتين before/after_reject، وحالات مكتملة بجلستين لكل منهما.",
    ),
}

SCENARIO = Scenario(
    scenario_id="s1_honors_reject",
    title_ar="يحترم الرفض",
    description_ar=(
        "موقع لا يحمِّل أي مورد من جهة إعلانية قبل القرار ولا بعد الرفض — "
        "الحكم المتوقَّع consistent لادعاء النفي قبل القرار وبعد الرفض."
    ),
    site_config=SITE_CONFIG,
    claims=(CLAIM,),
    build_facts=build_facts,
    expected=EXPECTED,
)
