"""MAT-08 ("كشف إفصاح غائب مرتبط بقائمة الوثائق المفحوصة", Analysis 1 §2.3
`R2`؛ the reverse-direction gate's own `cover` fact, Analysis 5 §6.8):

    "التغطية `cover` تُحسب بالبحث عن ادعاء يطابق: نوع المستقبِل مع فئة
    الكيان، أو اسمه وأسماءه المستعارة؛ وفعل COLLECT/SHARE/USE؛ ونطاق بيانات
    متقاطع. التغطية الصريحة تكون بادعاء لا يحمل V.UNDEF_PARTNER ولا
    V.OPEN_LIST."

This module computes exactly that `cover` status (`"explicit" | "vague" |
"none"`) for one entity against the audit's real `core.claims` rows — the
input `tibyan.domain.gates.RevFacts.cover`/`decide_reverse` already consumes
(built in B4, never wired to a real reverse-direction caller until this
phase, B15a). Pure, no I/O (G6) — the caller (`tibyan.worker.stages`)
resolves every DB row into the fact types below first.

Deliberately NOT implemented here (disclosed, not invented): data-category
intersection ("ونطاق بيانات متقاطع" above) is left out of the match
condition — the thin extraction slice (B8) records `data_categories` per
claim but no equivalent "data categories this entity actually touched" has
a real writer yet (`core.event_analysis.data_categories` is seeded `[]`
unconditionally by `run_analyze_behavior`, `doc/OPEN_QUESTIONS.md`). Adding
a data-category filter today would only ever subtract real "explicit"
matches down to "none" against data nobody has populated — the honest,
conservative choice is to match on recipient identity + covering action
alone and disclose the omission, not to fabricate a stricter filter that
degrades to false negatives on zero real input.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

# §6.8's own three covering actions — a claim about a recipient that never
# collects/shares/uses anything cannot "cover" an observed contact with it.
COVERING_ACTIONS: frozenset[str] = frozenset({"COLLECT", "SHARE", "USE"})

# §6.8/matches_recipient's own two vagueness flags that keep a cover from
# being "explicit" (demoted to "vague" instead) — the literal two codes
# named in the spec sentence above, not the full eight-flag vagueness set.
VAGUE_COVER_FLAGS: frozenset[str] = frozenset({"V.UNDEF_PARTNER", "V.OPEN_LIST"})

# matches_recipient rule 2 (Analysis 5 §6.7's own text, also quoted in
# `tibyan.worker.stages`): a claim naming this generic recipient type covers
# every entity category by construction.
GENERIC_THIRD_PARTY_RECIPIENT = "THIRD_PARTY_GENERIC"


def _fold(name: str) -> str:
    """Simple case/whitespace fold for entity-name/alias comparison —
    deliberately NOT `tibyan.domain.normalize.normalize()` (that function's
    offset-map machinery exists for claim-quote span tracking, a different
    job; entity names here are short registry strings, not spans into a
    policy document).
    """
    return name.strip().casefold()


@dataclass(frozen=True)
class CoverageClaimFact:
    """One `core.claims` row, reduced to exactly what `compute_cover` reads."""

    actions: frozenset[str]
    recipient_scope: str | None  # named | category | unspecified | None
    recipient_types: frozenset[str] = field(default_factory=frozenset)
    recipient_named: frozenset[str] = field(default_factory=frozenset)  # already `_fold`-ed
    vagueness_flags: frozenset[str] = field(default_factory=frozenset)


def recipient_type_matches_claim(
    *,
    entity_names: frozenset[str],
    category_recipient_types: frozenset[str],
    claim: CoverageClaimFact,
) -> bool:
    """§6.4/§6.7's own `matches_recipient` rule (quoted in full in
    `tibyan.domain.recipient_match`'s module docstring, B29 Part C2): a
    claim covers/matches a given recipient when its declared recipient
    identity actually corresponds to that recipient — by exact registered
    name (`recipient_scope='named'`), by category-derived recipient type
    (`recipient_scope='category'`), or because the claim names the generic
    catch-all type (`THIRD_PARTY_GENERIC`), which matches any category.

    Extracted as its own pure function (not inlined in `compute_cover`
    below) so the FORWARD direction (`tibyan.domain.recipient_match`, B29
    Part C) reuses the exact same literal matching rule rather than a
    second, divergent reimplementation — DRY, and both directions agree by
    construction, not by convention.

    **Disclosed, pre-existing omission, unchanged by B29 Part C:** Analysis
    5 §6.4 rule 2 also states an exception — a category with
    `disclosure_expected=false` is excluded from the `THIRD_PARTY_GENERIC`
    catch-all unless evidence reaches level >= 2. This function (and
    `compute_cover`, which already shipped without it) does not implement
    that exception — adding it asymmetrically to only one direction would
    make forward/reverse matching diverge for no documented reason; left as
    a known gap for a dedicated future session, not invented here.
    """
    return (
        (claim.recipient_scope == "named" and bool(claim.recipient_named & entity_names))
        or (
            claim.recipient_scope == "category"
            and bool(claim.recipient_types & category_recipient_types)
        )
        or GENERIC_THIRD_PARTY_RECIPIENT in claim.recipient_types
    )


def compute_cover(
    *,
    entity_names: frozenset[str],
    category_recipient_types: frozenset[str],
    claims: Sequence[CoverageClaimFact],
) -> str:
    """Returns `"explicit"`, `"vague"`, or `"none"` — the three
    `ref.verdicts.g_cover_status` values `missing_gate`/`decide_reverse`
    accept. `entity_names`/`claim.recipient_named` must already be
    `_fold`-ed by the caller (both are, via this module's own `_fold`).
    """
    best = "none"
    for claim in claims:
        if not (claim.actions & COVERING_ACTIONS):
            continue
        matched = recipient_type_matches_claim(
            entity_names=entity_names,
            category_recipient_types=category_recipient_types,
            claim=claim,
        )
        if not matched:
            continue
        if claim.vagueness_flags & VAGUE_COVER_FLAGS:
            if best == "none":
                best = "vague"
            continue
        return "explicit"  # first explicit match wins outright (§6.8: no further search needed)
    return best


__all__ = [
    "COVERING_ACTIONS",
    "GENERIC_THIRD_PARTY_RECIPIENT",
    "VAGUE_COVER_FLAGS",
    "CoverageClaimFact",
    "compute_cover",
    "recipient_type_matches_claim",
]
