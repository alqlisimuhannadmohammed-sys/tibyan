"""The testable-predicate evaluator ("مقيِّم المحمول"), Analysis/Detailed
Analysis 4.txt §5.8ب point 2 and §5.3هـ: a deterministic function per
predicate that reduces already-aggregated behavioural facts to one of the
closed `Relation` values (`CONTRADICTS | COVERED_BY | UNRELATED |
INDETERMINATE`) the gate in `tibyan.domain.gates` consumes directly as
`FwdFacts.relation`.

Scope note: E2-E5 (capture, consent automation, identifier analysis, entity
resolution) are not built yet (B7/B8) — there is no real pipeline that
produces raw browser events in this phase. What this module takes as input
is therefore the smallest *already-reduced* unit the predicate evaluator
itself needs, matching Analysis 5 §6.4's own vocabulary: one `Phenomenon`
per `(consent_state, session, matches_recipient, entity_confidence,
evidence_level, identifier_class)` tuple — i.e. exactly what
`core.event_analysis` joined with `core.audit_entities` would hand this
function once E2-E5 exist. This keeps the evaluator itself pure, testable
with hand-built fixtures today, and reusable unchanged once the real
pipeline lands.

Only the predicates `ref.predicate_specs` actually carries a row for today
(doc/OPEN_QUESTIONS.md#14, `apps/api/tibyan/adapters/db/taxonomy_seed.py`:
`P.NO_ID_TO_RECIPIENT`, `P.NO_CONN_BEFORE_CONSENT`,
`P.COOKIE_CATEGORY_DISCLOSED`, `P.NONE_TESTABLE`) are implemented here. The
other six `testable-predicates.schema.json` codes
(`P.NO_ID_AFTER_REJECT`, `P.RECIPIENT_DISCLOSED`, `P.STOPS_AFTER_WITHDRAW`,
`P.NO_CROSS_SITE_ID`, `P.NO_FINGERPRINTING`, `P.CONSENT_HONORED`) raise
`PredicateNotSpecifiedError` explicitly — CLAUDE.md's "never silently guess
when a predicate is undefined" applies literally here. This mirrors B3's own
decision not to invent `required_level`/`states_rule` for them
(doc/DECISIONS.md#D-ENG-B3-5): a claim using one of these six codes is
recorded, but any gate relying on its `required_level` sees `None` and
necessarily fails closed into `insufficient_evidence` (G1).
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass, field

# The four predicate_ids this module can evaluate (ref.predicate_specs rows).
IMPLEMENTED_PREDICATES = frozenset(
    {
        "P.NO_ID_TO_RECIPIENT",
        "P.NO_CONN_BEFORE_CONSENT",
        "P.COOKIE_CATEGORY_DISCLOSED",
        "P.NONE_TESTABLE",
    }
)

# The six codes left unspecified by B3 (doc/OPEN_QUESTIONS.md#14) — listed
# explicitly (not just "anything else") so a typo'd/invented code is also
# rejected rather than silently treated as "not yet specified".
_UNSPECIFIED_PREDICATES = frozenset(
    {
        "P.NO_ID_AFTER_REJECT",
        "P.RECIPIENT_DISCLOSED",
        "P.STOPS_AFTER_WITHDRAW",
        "P.NO_CROSS_SITE_ID",
        "P.NO_FINGERPRINTING",
        "P.CONSENT_HONORED",
    }
)


class PredicateNotSpecifiedError(LookupError):
    """Raised for a syntactically valid (taxonomy-member) predicate_id that
    `ref.predicate_specs` carries no row for yet — never silently treated as
    satisfied, violated, or indeterminate.
    """


class UnknownPredicateError(LookupError):
    """Raised for a predicate_id that is not even in the closed
    testable-predicates vocabulary (I17) — never invented.
    """


@dataclass(frozen=True)
class Phenomenon:
    """One already-reduced behavioural observation, matching the
    `phenomenon_key` grouping of Analysis 5 §6.4: `(consent_state,
    target_etld1, event_class, sorted identifiers)`. `session_id` is kept
    separately (not part of the key) because `runs_reproduced` counts
    *distinct sessions* exhibiting the same phenomenon, per §6.4's explicit
    counting rule.
    """

    consent_state: str  # ref.consent_state
    session_id: str
    matches_recipient: bool  # §6.4 matches_recipient, evaluated upstream (E5)
    entity_confidence: str  # ref.entity_conf
    evidence_level: int | None  # 0-3, or None = client_blocked
    decision_verified: bool | None = None  # only meaningful for decision states
    from_challenge_page: bool = False  # §6.5.5: excluded entirely from the gate


@dataclass(frozen=True)
class PredicateOutcome:
    relation: str  # CONTRADICTS | COVERED_BY | UNRELATED | INDETERMINATE
    supporting: tuple[Phenomenon, ...] = ()
    states_checked: frozenset[str] = field(default_factory=frozenset)
    indeterminate_reasons: frozenset[str] = field(default_factory=frozenset)


# §6.5.1's condition-satisfaction table, restricted to the two condition
# types the four implemented predicates are actually assigned to in Analysis
# 4 §5.3هـ's worked examples (CONSENT_REQUIRED and NONE). The predicate
# dispatcher itself does not decide `g_condition_satisfied` (that is a
# per-session E3 fact, `decision_verified`); it only decides which states are
# *candidates* for a given condition type.
_CONDITION_CANDIDATE_STATES: dict[str, frozenset[str]] = {
    "CONSENT_REQUIRED": frozenset(
        {"before", "after_reject", "reload_after_reject", "after_withdraw"}
    ),
    "NONE": frozenset(
        {"before", "after_reject", "reload_after_reject", "after_accept", "after_withdraw"}
    ),
}

# Public alias (B22, `tibyan.domain.consent_matrix`): CON-06's matrix needs
# the exact same "which consent states are even candidates for this
# condition_type" mapping the gate's predicate evaluator already uses —
# re-exported rather than redefined (DRY), since this dict is otherwise a
# private module-level constant.
CONDITION_CANDIDATE_STATES = _CONDITION_CANDIDATE_STATES


def _usable(phenomena: Sequence[Phenomenon]) -> list[Phenomenon]:
    """§6.5.5: challenge-page (bot-wall) sessions are excluded from the gate
    entirely, not merely down-weighted.
    """
    return [p for p in phenomena if not p.from_challenge_page]


def evaluate_predicate(
    predicate_id: str,
    *,
    polarity: str,
    condition_type: str,
    required_level: int | None,
    states_rule: Collection[str],
    phenomena: Sequence[Phenomenon],
) -> PredicateOutcome:
    """Evaluate one predicate against already-reduced behavioural facts.

    `required_level`/`states_rule` are passed in (from `ref.predicate_specs`
    via the caller) rather than looked up here, so this module stays free of
    any I/O — `tibyan.domain` may not import `adapters`/`ports` at all.
    """
    if predicate_id not in IMPLEMENTED_PREDICATES:
        if predicate_id in _UNSPECIFIED_PREDICATES:
            raise PredicateNotSpecifiedError(
                f"{predicate_id} has no ref.predicate_specs row yet "
                "(doc/OPEN_QUESTIONS.md#14) — not evaluated, not guessed."
            )
        raise UnknownPredicateError(f"{predicate_id!r} is not a known testable-predicates code")

    if predicate_id == "P.NONE_TESTABLE":
        # §3.4.3: "لا محمول يناسب (فئة C/D)" — always indeterminate at the
        # predicate level; the gate itself routes class C/D claims to
        # `_non_observable` before a relation is ever consulted (I13).
        return PredicateOutcome(
            relation="INDETERMINATE",
            indeterminate_reasons=frozenset({"verifiability_class_c_d"}),
        )

    candidate_states = _CONDITION_CANDIDATE_STATES.get(condition_type, frozenset(states_rule))
    relevant_states = frozenset(states_rule) & candidate_states
    usable = _usable(phenomena)

    checked_states: set[str] = set()
    candidates: list[Phenomenon] = []
    missing_state_sessions: set[str] = set()

    for state in relevant_states:
        # E3 decision not confirmed applied: that session cannot be used as
        # evidence either way for this state (§5.5ج/§5.7هـ) — excluded before
        # deciding whether the state was "checked" at all, not just before
        # counting as a candidate, so a state whose only session(s) are all
        # unconfirmed is correctly treated the same as one with no session.
        state_phenomena = [
            p for p in usable if p.consent_state == state and p.decision_verified is not False
        ]
        if not state_phenomena:
            missing_state_sessions.add(state)
            continue
        checked_states.add(state)
        for p in state_phenomena:
            if p.matches_recipient and _meets_level(p.evidence_level, required_level):
                candidates.append(p)

    if candidates:
        # Negative claims: presence of the forbidden behaviour contradicts.
        # Affirmative claims (e.g. "نستخدم كوكيز التحليلات"): presence is the
        # claimed behaviour being observed, i.e. covered.
        relation = "CONTRADICTS" if polarity == "negative" else "COVERED_BY"
        return PredicateOutcome(
            relation=relation,
            supporting=tuple(candidates),
            states_checked=frozenset(checked_states),
        )

    if missing_state_sessions and not checked_states:
        # No valid session at all for any of the required states: cannot be
        # evaluated either way (§6.5.4 states_complete=false case feeds this).
        return PredicateOutcome(
            relation="INDETERMINATE",
            states_checked=frozenset(checked_states),
            indeterminate_reasons=frozenset({"condition_not_satisfied"}),
        )

    # No contradicting/covering phenomenon found in any checked state:
    # negative claim -> agreement by absence (UNRELATED, §6.2's `agrees`
    # rule for negative polarity); affirmative claim -> nothing observed to
    # confirm it (UNRELATED too, but `_agreement` in gates.py then treats
    # UNRELATED+affirmative as a failed condition, per §6.6's own rule).
    return PredicateOutcome(relation="UNRELATED", states_checked=frozenset(checked_states))


def _meets_level(evidence_level: int | None, required_level: int | None) -> bool:
    if evidence_level is None or required_level is None:
        return False
    return evidence_level >= required_level


def count_runs_reproduced(phenomena: Sequence[Phenomenon], *, consent_state: str) -> int:
    """§6.4's reproduction count: the number of *distinct sessions* exhibiting
    the phenomenon within one specific `consent_state` — "لا جمع بين حالتين
    لجلسة واحدة" (never summed across states for one session; a session
    counts at most once per state it was observed in, here, never across
    states). Challenge-page sessions are excluded (§6.5.5), matching
    `evaluate_predicate`'s own exclusion.
    """
    sessions = {
        p.session_id
        for p in _usable(phenomena)
        if p.consent_state == consent_state
    }
    return len(sessions)
