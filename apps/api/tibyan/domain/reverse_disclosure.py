"""MAT-07 ("الإفصاح العكسي" / reverse disclosure, `Analysis/Detailed
Analysis 2.txt` §3.14 — "التعريف النهائي") — R3's second kickoff feature
(`doc/phases/R3-SCOPE.md#B26`), catalogued `Analysis 1 §2.3` as "**فكرة
جديدة**".

> **الإفصاح العكسي:** ادعاء إيجابي (تصريح بممارسة أو جهة) من الفئة A أو B،
> لم يُرصد له حدث مقابل في الفحص.
> - **ليس تناقضاً** ولا "متسقاً". قد تكون الأداة لا تُحمَّل إلا في صفحات
>   أخرى أو بعد تسجيل الدخول أو في ظروف لم نحاكها.
> - **الصيغة الثابتة:** "ذكرت السياسة [كذا]، ولم يُرصد في هذا الفحص ما
>   يقابله ضمن [النطاق]".
> - **لا يُنتج** لوناً ولا يدخل في الحكم، ويرافقه حد `scope_pages_limited`
>   دائماً.

Pure domain code: no I/O, no clock, no randomness, no framework import
(`domain-is-pure` import-linter contract — matches `tibyan.domain.
lang_alignment`/`tibyan.domain.regulatory` exactly).

**Engineering reading of "لم يُرصد له حدث مقابل في الفحص" (`doc/
DECISIONS.md#D-ENG-R3-MAT07-1`):** Analysis gives no field-level algorithm
beyond the prose above, so this module reuses a relation the codebase
*already* computes for exactly this situation rather than inventing a new
one. `tibyan.domain.predicates.evaluate_predicate`'s own docstring says it
outright for the affirmative+no-evidence case: "affirmative claim ->
nothing observed to confirm it (UNRELATED too...)" — i.e. `core.matches.
relation == 'UNRELATED'` for an affirmative-polarity claim IS the real,
already-computed "no corresponding event in the scan" fact (`run_match`,
`tibyan.worker.stages`). This module adds nothing to that computation; it
only decides, from the claim's own already-known `polarity`/`verifiability`
plus that already-computed `relation`, whether MAT-07's Observation fires.

**Why this never changes `core.verdicts` (I18):** the forward gate
(`tibyan.domain.gates._agreement`) already independently routes this exact
same `UNRELATED`+affirmative combination to `insufficient_evidence` (never
`direct_contradiction`/`consistent`) — Analysis's "ليس تناقضاً ولا متسقاً"
literally matches that existing routing. MAT-07 is a second, purely
informational read of the same already-decided fact, never a second
verdict and never a change to the first one.

**Verifiability classes A/B only (I13):** `verifiability in {'C', 'D'}`
never reaches this far in Analysis's own text ("من الفئة A أو B") — I13
also separately forbids C from ever producing a Direct/Potential/Consistent
verdict, which is consistent with, but not the same rule as, this filter.

**Why no "[النطاق]" placeholder ever names a specific page/document list
(disclosed, not invented):** the real pipeline (B8 thin slice) does not yet
track which pages were actually fetched as a structured list per audit —
only the closed limitation code `scope_pages_limited` ("اقتصر الرصد على
صفحات محددة", `packages/schemas/src/schema/taxonomy/
limitation-codes.schema.json`) names the scope restriction at all. The
fixed template below therefore says "نطاق هذا الفحص" (this scan's scope)
literally, and the Observation's own `limitations` always carries
`scope_pages_limited` alongside it (per the spec's own "دائماً") so a reader
sees the concrete restriction in the adjacent, already-closed-vocabulary
field rather than a free-text scope description invented here.
"""

from __future__ import annotations

from dataclasses import dataclass

# Analysis's own literal filter: "ادعاء إيجابي ... من الفئة A أو B".
POSITIVE_VERIFIABILITY_CLASSES: frozenset[str] = frozenset({"A", "B"})

# The one closed `limitation` code the spec says must *always* accompany
# this Observation ("ويرافقه حد scope_pages_limited دائماً") — already a
# member of `ref.taxonomy_terms (kind='limitation')` since B2/B3, not new.
ALWAYS_LIMITATION = "scope_pages_limited"


@dataclass(frozen=True)
class DeclaredPracticeFact:
    """One `core.claims` row joined with its own `core.matches` row — every
    field name matches a real column already read by `run_match`/`run_gate`
    (`tibyan.worker.stages`), so the caller builds this straight from a SQL
    row with no extra mapping layer (same discipline as `tibyan.domain.
    lang_alignment.LangClaimFacts`).
    """

    claim_id: str
    polarity: str  # affirmative | negative
    verifiability: str  # ref.verif_class: A | B | C | D
    relation: str  # core.matches.relation: CONTRADICTS | COVERED_BY | UNRELATED | INDETERMINATE
    quote_text: str


@dataclass(frozen=True)
class DeclaredNotObservedFinding:
    claim_id: str
    quote_text: str
    statement_ar: str
    detail: dict[str, object]


def detect_declared_not_observed(fact: DeclaredPracticeFact) -> DeclaredNotObservedFinding | None:
    """Analysis §3.14's whole rule in one pure function: `None` unless the
    claim is a positive, class A/B declaration (`أو` 10 cannot reach here
    before run_match) whose own already-computed relation is `UNRELATED`
    ("نفي" cannot be a "declared practice" at all — only `affirmative` is).
    """
    if fact.polarity != "affirmative":
        return None
    if fact.verifiability not in POSITIVE_VERIFIABILITY_CLASSES:
        return None
    if fact.relation != "UNRELATED":
        return None
    statement_ar = (
        f"ذكرت السياسة: «{fact.quote_text}»، "
        "ولم يُرصد في هذا الفحص ما يقابله ضمن نطاق هذا الفحص."
    )
    return DeclaredNotObservedFinding(
        claim_id=fact.claim_id,
        quote_text=fact.quote_text,
        statement_ar=statement_ar,
        detail={"verifiability": fact.verifiability, "relation": fact.relation},
    )


__all__ = [
    "ALWAYS_LIMITATION",
    "POSITIVE_VERIFIABILITY_CLASSES",
    "DeclaredNotObservedFinding",
    "DeclaredPracticeFact",
    "detect_declared_not_observed",
]
