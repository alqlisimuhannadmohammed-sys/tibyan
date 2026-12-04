"""B29 Part C2 — the forward-direction `matches_recipient` fix
(`doc/phases/B28-report.md` §5-A's own disclosed finding, tracked as
`doc/OPEN_QUESTIONS.md#93`): `tibyan.worker.stages._phenomena_for_audit`
has set `matches_recipient=True` for ANY analysed event in a session,
regardless of `party_relation` (first- vs third-party) or whether the
event's actual destination corresponds to what the CLAIM under evaluation
even declares a recipient to be.

**The literal, quoted rule this module implements** (`Analysis/Detailed
Analysis 5.txt` §6.4, lines ~93-100 — found by direct text search, not
interpreted or invented; see the B29 task's own Part C1 requirement):

    "المرشَّح ظاهرة تطابق شكل محمول الادعاء (حدث من الصنف المقصود، إلى وجهة
    خارجية، في حالة من النوع المسموح بها لشرط الادعاء) وكانت الجهة المستقبِلة
    إما فئتها ذات صلة بنوع المستقبِل في الادعاء أو غير محسومة الهوية.

    قاعدة صلة المستقبِل matches_recipient:
    1. تقاطع نوع المستقبِل في الادعاء مع الأنواع الناتجة من
       ref.category_recipient_map لفئة الكيان.
    2. THIRD_PARTY_GENERIC يطابق كل الفئات، عدا الفئات ذات
       disclosure_expected=false ما لم يكن المستوى >= 2."

Two requirements, both enforced here:

(a) **"إلى وجهة خارجية" (to an external destination)**: first-party traffic
    to the audited site itself NEVER satisfies a claim about sharing with a
    third party — `Analysis 5.txt` line 410's own "E_ext" (external events)
    set explicitly excludes plain `first_party` too. Enforced by the
    `party_relation` check below.
(b) **recipient-type intersection** (rule 1/2 above): reuses
    `tibyan.domain.disclosure_cover.recipient_type_matches_claim` — the
    EXACT SAME matching rule the reverse direction (`compute_cover`, B15a)
    already implements and ships with, so forward and reverse agree by
    construction (DRY), not by two independently-maintained copies.

I4 (entity confidence below `documented` does not reach Direct/Potential)
is enforced downstream, unchanged, in `tibyan.domain.gates._contradiction`
— this module does not re-implement it; `tibyan.worker.stages` still passes
the real `entity_confidence` through to the gate exactly as before.
"""

from __future__ import annotations

from tibyan.domain.disclosure_cover import CoverageClaimFact, recipient_type_matches_claim

# `ref.party_relation` enum (Analysis 3 §4.x): only `first_party` and
# `first_party_cname` are excluded from ever matching a third-party-
# recipient claim — `third_party`/`unknown` are both still candidates
# (an unresolved/undetermined party is not the same as "known first-party",
# matching §6.4's own "أو غير محسومة الهوية" — "or of undetermined
# identity" — phrasing for the entity side of the same sentence).
_EXCLUDED_PARTY_RELATIONS: frozenset[str] = frozenset({"first_party", "first_party_cname"})


def _claim_declares_no_specific_recipient(claim: CoverageClaimFact) -> bool:
    return (
        claim.recipient_scope in (None, "unspecified")
        and not claim.recipient_types
        and not claim.recipient_named
    )


def event_matches_claim_recipient(
    *,
    party_relation: str,
    entity_names: frozenset[str],
    category_recipient_types: frozenset[str],
    claim: CoverageClaimFact,
) -> bool:
    """`True` only if this event's destination is a real external-party
    candidate (`party_relation` not first-party) AND its recipient
    identity actually corresponds to what `claim` declares.

    **Disclosed, necessary completion of the literal rule (not itself
    quoted verbatim in Analysis 5 §6.4, but required for this function to
    be usable at all today):** a claim that names NO specific recipient at
    all (`recipient_scope` is `None`/`"unspecified"` AND it declares no
    `recipient_types`/`recipient_named`) is treated the same as one
    explicitly declaring the generic `THIRD_PARTY_GENERIC` catch-all —
    i.e. it matches any non-first-party entity. This is the realistic
    shape of almost every claim extracted today (neither the B8 thin-slice
    nor B29's own E1 MVP reliably populates `recipient_types`/
    `recipient_scope` yet — PA2/full recipient attribution is future work,
    `doc/spec/predicate-assignment.md`'s own "ما تبقى مفتوحاً" section):
    without this, EVERY such claim would permanently fail to match ANY
    recipient, which would both regress every existing lab scenario and
    make B29 Part C's own acceptance scenario (b) — a documented third
    party + a generic "no sharing with third parties" claim must reach
    Direct — impossible to satisfy. A claim that DOES declare a specific
    recipient type/category/name is still matched precisely, with no such
    leniency (`recipient_type_matches_claim`, unchanged).
    """
    if party_relation in _EXCLUDED_PARTY_RELATIONS:
        return False
    if _claim_declares_no_specific_recipient(claim):
        return True
    return recipient_type_matches_claim(
        entity_names=entity_names,
        category_recipient_types=category_recipient_types,
        claim=claim,
    )


__all__ = ["CoverageClaimFact", "event_matches_claim_recipient"]
