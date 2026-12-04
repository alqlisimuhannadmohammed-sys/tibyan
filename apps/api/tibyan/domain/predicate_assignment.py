"""B29 Part B3 (PA — Predicate Assignment): a deterministic, pure function
mapping a claim's own CLOSED fields (never the model's free-text) to one of
the four real `ref.predicate_specs` codes seeded today — or `None` when no
literal pattern from `doc/spec/predicate-assignment.md` (a DRAFT, pending
owner review — see that file's own header) matches.

**This is a bounded, disclosed draft, not a complete predicate-assignment
system (nقطة توقف 5):** `Analysis/Detailed Analysis 4.txt` promises a full
table "في `docs/spec/predicate-assignment.md` مع اختبارات" that was never
actually written before this phase, and only gives one non-exhaustive
example table. `ref.predicate_specs` itself only has `required_level`/
`states_rule` for 4 of the 10 `testable-predicates.schema.json` codes
(`tibyan.adapters.db.taxonomy_seed.PREDICATE_SPECS`) — assigning any of the
other 6 would immediately fail `tibyan.domain.predicates.evaluate_predicate`
with `PredicateNotSpecifiedError` (`doc/DECISIONS.md#D-ENG-B3-5`), so this
function never produces them. Returning `None` for anything that does not
literally match one of the patterns below is correct, not a limitation to
silently fix later — `doc/spec/predicate-assignment.md` says explicitly
that this is intended: a claim with no assigned predicate stays in
verifiability class C/D and never reaches Direct/Potential/Consistent
(I13), without being an error or dropping the audit.
"""

from __future__ import annotations

from collections.abc import Collection

_TRANSMISSION_ACTIONS: frozenset[str] = frozenset({"COLLECT", "SHARE", "SELL", "TRANSFER_XB"})
_HIGH_RISK_ID_CATEGORIES: frozenset[str] = frozenset(
    {"ID.COOKIE", "ID.DEVICE_AD", "ID.FINGERPRINT", "ID.NETWORK", "ACT.BROWSING"}
)


def assign_predicate(
    *,
    polarity: str,
    condition_type: str,
    actions: Collection[str],
    data_categories: Collection[str],
    verifiability: str,
) -> str | None:
    """Returns one of the 4 seeded `predicate_id` codes, or `None` (no
    literal pattern matched — the claim is left without an assigned
    predicate, per this draft's own disclosed scope limit).

    `verifiability` is read, not recomputed, from `tibyan.domain.
    verifiability.classify_verifiability`'s own output for this same claim
    — the class-C branch there already covers exactly the "`RETAIN`/
    `DELETE`/`PROTECT` أو فئات غير مرصودة" case
    `doc/spec/predicate-assignment.md` names for `P.NONE_TESTABLE`.
    """
    actions_set = frozenset(actions)
    data_set = frozenset(data_categories)

    if verifiability == "C":
        return "P.NONE_TESTABLE"

    if polarity == "affirmative":
        if "ID.COOKIE" in data_set and actions_set & {"COLLECT", "USE"}:
            return "P.COOKIE_CATEGORY_DISCLOSED"
        return None

    if polarity != "negative":
        return None

    if condition_type in ("NONE", "CONTRACT_NECESSITY"):
        # Owner decision 2026-11-27 (B30 §0b, `doc/DECISIONS.md`): an
        # absolute negation alone is not enough — it must still name a
        # transmission action, exactly like the `CONSENT_REQUIRED` branch
        # below, or this stays unassigned rather than over-claiming
        # `P.NO_ID_TO_RECIPIENT` for a claim that never says anything is
        # transmitted at all (e.g. "we never retain X").
        #
        # VERDICT-POWER phase 0/1: a real, live claim ("We do not regularly
        # share any personal data ... to any third party", un.org) carries
        # `condition_type="CONTRACT_NECESSITY"` (an explicit "except as
        # necessary to fulfil a contract" exception) and fell through to
        # `None` here even though it is class B and the observable test is
        # identical to the unconditional-negation case: "was a third-party
        # recipient actually observed". The exception narrows WHEN sharing
        # is permitted, not WHETHER the browser-observable test applies, so
        # it is folded into the same branch as `NONE` rather than given a
        # new predicate or a weaker test — same required_level/states_rule,
        # same gate, nothing about `P.NO_ID_TO_RECIPIENT` itself changes.
        if actions_set & _TRANSMISSION_ACTIONS:
            return "P.NO_ID_TO_RECIPIENT"
        return None

    if condition_type == "CONSENT_REQUIRED":
        transmission = actions_set & _TRANSMISSION_ACTIONS
        if not transmission:
            return None
        high_risk = data_set & _HIGH_RISK_ID_CATEGORIES
        if high_risk:
            return "P.NO_ID_TO_RECIPIENT"
        if not data_set:
            return "P.NO_CONN_BEFORE_CONSENT"
        return None

    return None


__all__ = ["assign_predicate"]
