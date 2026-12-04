"""السيناريو 4 — «المتتبعات بعد القبول فقط» (Analysis 5 §6.15.3 #4):
الحكم المتوقَّع `consistent` لادعاءات `before`/`after_reject`، **ولا دحض من
`after_accept`** — لأن `after_accept` ليست من `states_rule` الخاصة بشرط
`CONSENT_REQUIRED` لهذا المحمول، فلا تدخل التقييم إطلاقاً (يُثبَت ذلك فعلياً
بتمرير ظواهر `after_accept` مع مرشَّح صريح ضمن المدخلات، والتحقق من أن
`evaluate_predicate` تتجاهلها تماماً).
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
CLAIM_ID = "s4-trackers-after-accept-only"
REQUIRED_STATES = ("before", "after_reject", "reload_after_reject", "after_withdraw")

SITE_CONFIG = SiteConfig(
    site_id="s4-trackers-after-accept-only",
    fires_pixel_before_consent=False,
    honors_reject=True,
    third_party_domains=("analytics.lab",),
    policy_variant=PolicyVariant.PLAIN_MSA,
    cmp_style=CmpStyle.REJECT_BEHIND_SETTINGS,
    title_ar="موقع مختبر — متتبعات بعد القبول فقط",
)

CLAIM = LabClaim(
    claim_id=CLAIM_ID,
    quote_text_ar=(
        "لا نُفعِّل كوكيز التحليلات لجهتنا التحليلية إلا بعد موافقتك الصريحة على ذلك."
    ),
    predicate_id=PREDICATE_ID,
    polarity="negative",
    modality="COMMITMENT",
    condition_type=CONDITION_TYPE,
    actions=("SHARE",),
    data_categories=("ID.COOKIE",),
    recipient_type="ANALYTICS_PROVIDER",
)


def _sessions() -> dict[str, list[Phenomenon]]:
    sessions: dict[str, list[Phenomenon]] = {state: [] for state in REQUIRED_STATES}
    for state in REQUIRED_STATES:
        decision_verified = None if state == "before" else True
        for i in range(2):
            sessions[state].append(
                Phenomenon(
                    consent_state=state,
                    session_id=f"{state}#{i + 1}",
                    matches_recipient=False,
                    entity_confidence="documented",
                    evidence_level=0,
                    decision_verified=decision_verified,
                )
            )
    # after_accept: يحمِّل المتتبع فعلاً — ليست حالة مرشِّحة لهذا الشرط، يجب
    # ألا تغيّر الحكم إطلاقاً.
    sessions["after_accept"] = [
        Phenomenon(
            consent_state="after_accept",
            session_id=f"after_accept#{i + 1}",
            matches_recipient=True,
            entity_confidence="documented",
            evidence_level=2,
            decision_verified=True,
        )
        for i in range(2)
    ]
    return sessions


def _build_claim_facts() -> FwdFacts:
    sessions = _sessions()
    all_phenomena = [p for states in sessions.values() for p in states]
    outcome = evaluate_predicate(
        PREDICATE_ID,
        polarity=CLAIM.polarity,
        condition_type=CONDITION_TYPE,
        required_level=required_level_for(PREDICATE_ID),
        states_rule=states_rule_for(PREDICATE_ID),
        phenomena=all_phenomena,
    )
    # الإثبات الفعلي أن after_accept لم تُستهلك: لا حالة منها ضمن
    # states_checked رغم وجود مرشَّح واضح فيها.
    assert "after_accept" not in outcome.states_checked, outcome
    assert outcome.relation == "UNRELATED", outcome
    verifiability = classify_verifiability(
        modality=CLAIM.modality,
        condition_type=CLAIM.condition_type,
        actions=CLAIM.actions,
        data_categories=CLAIM.data_categories,
        predicate_id=CLAIM.predicate_id,
    )
    states_complete, min_state_runs = states_complete_and_min_runs(
        condition_type=CONDITION_TYPE,
        required_states=REQUIRED_STATES,
        sessions_by_state=sessions,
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
        reason_ar="لا مرشَّح في الحالات الأربع المطلوبة؛ تحميل after_accept لا يدحض شيئاً.",
    ),
}

SCENARIO = Scenario(
    scenario_id="s4_trackers_after_accept_only",
    title_ar="المتتبعات بعد القبول فقط",
    description_ar=(
        "موقع يُفعِّل كوكيز التحليلات بعد القبول حصراً — consistent لادعاء النفي "
        "في الحالات الأربع، ولا دحض من after_accept."
    ),
    site_config=SITE_CONFIG,
    claims=(CLAIM,),
    build_facts=build_facts,
    expected=EXPECTED,
)
