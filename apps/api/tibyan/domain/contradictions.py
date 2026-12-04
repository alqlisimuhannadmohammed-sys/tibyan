"""POL-09: اكتشاف التناقضات الداخلية ("PoliCheck") — Analysis/Detailed
Analysis 4.txt §5.3(و):

> أزواج مرشّحة بتقاطع (الفئة، الإجراء، نوع المستقبِل) وقطبية متعاكسة وشروط
> متوافقة. استثناء صريح لا يُعدّ تناقضاً (نفي عام + استثناء مذكور في ادعاء
> منفصل بنطاق). التحقق بقاعدة، ثم detect_contradictions للمرشحين الغامضين.
> الوسم method = rule | llm | rule+llm. اقتباس الطرفين يُتحقق منه.

Pure domain code: no I/O, no clock, no randomness, no framework import
(`domain-is-pure` import-linter contract). This module is the rule-based
half only (`method="rule"`): it finds and resolves every candidate pair that
the structural rule can decide on its own. The llm-assisted half for
genuinely ambiguous candidates (`method="llm"`/`"rule+llm"`) needs a live
LLM call through the `LLMProvider` port and is explicitly not built here —
`core.contradictions.method` already has three closed values precisely so a
later phase can add that without a schema change (`doc/OPEN_QUESTIONS.md`).

**The real gap this closes (B17):** `core.contradictions` (and the
`FwdFacts.internal_contradiction` field `tibyan.domain.gates` has consumed
since B4) have existed since B2/B3 with zero writer and zero detector
anywhere — `tibyan.worker.stages.run_gate` hardcoded
`internal_contradiction=False` unconditionally. `find_contradictions` here
is the first real detector; `tibyan.worker.stages` (B17) now runs it over
every claim actually extracted for an audit and writes real
`core.contradictions` rows.

**Engineering reading of "تقاطع (الفئة، الإجراء، نوع المستقبِل)" + "شروط
متوافقة" + the exception rule, recorded as `doc/DECISIONS.md#D-ENG-B17-2`**
(Analysis does not give a field-level algorithm, so none is invented beyond
what is written below — logged as an assumption, calibratable later):

- *Candidate*: `actions`, `data_categories`, and `recipient_types` each have
  a non-empty intersection (an empty `recipient_types` on either side is
  treated as "unspecified", which intersects with anything — a claim that
  never names a recipient type cannot structurally rule a candidate out),
  AND polarity differs, AND conditions are "compatible" (`_conditions_
  compatible`: equal, or either side is unconditional `"NONE"` — an
  unconditional claim conflicts with a conditional one regardless of the
  other's specific condition).
- *Type*: `CROSS_DOC` if the two claims come from different documents,
  `CROSS_LANG` if they are tagged with a different `language`, else
  `POLARITY` (the literal "قطبية متعاكسة" case within one document/
  language). `SCOPE`/`PURPOSE`/`RETENTION` are not classified by this
  rule-based pass — they need semantic judgment beyond lexical/structural
  comparison (disclosed gap, `doc/OPEN_QUESTIONS.md`), not invented here.
- *Exception sweep* ("نفي عام + استثناء مذكور في ادعاء منفصل بنطاق"): a
  candidate is ruled out (never reported) when the negative claim is a
  broad, unscoped general negation (`recipient_scope == "unspecified"`) and
  the affirmative claim is itself narrowly scoped (`recipient_scope` in
  `{"named", "category"}`) with a stated purpose (`purposes` non-empty) —
  i.e. it reads as a documented, narrower exception to the general negation
  rather than a hidden conflict with it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

CONTRADICTION_TYPES: frozenset[str] = frozenset(
    {"POLARITY", "SCOPE", "PURPOSE", "RETENTION", "CROSS_DOC", "CROSS_LANG"}
)


@dataclass(frozen=True)
class ContradictionClaimFacts:
    """The smallest per-claim fact set `find_contradictions` needs — every
    field name matches a real `core.claims` column (`apps/api/migrations/
    sql/0002_core.sql`), so the worker can build this straight from a SQL
    row with no extra mapping layer.
    """

    claim_id: str
    document_id: str
    language: str  # ar | en | mixed
    polarity: str  # negative | affirmative
    condition_type: str
    actions: frozenset[str]
    data_categories: frozenset[str]
    recipient_types: frozenset[str] = field(default_factory=frozenset)
    recipient_scope: str = "unspecified"  # named | category | unspecified
    purposes: frozenset[str] = field(default_factory=frozenset)


@dataclass(frozen=True)
class ContradictionFinding:
    claim_a: str
    claim_b: str
    type: str
    method: str  # rule | llm | rule+llm — this module only ever emits "rule"
    detail: dict[str, object]

    def __post_init__(self) -> None:
        if self.type not in CONTRADICTION_TYPES:
            raise ValueError(f"{self.type!r} is not one of {sorted(CONTRADICTION_TYPES)}")
        if self.claim_a == self.claim_b:
            raise ValueError("a claim cannot contradict itself")


def _conditions_compatible(a: str, b: str) -> bool:
    return a == b or a == "NONE" or b == "NONE"


def _is_scoped_exception(
    negative: ContradictionClaimFacts, affirmative: ContradictionClaimFacts
) -> bool:
    """doc/DECISIONS.md#D-ENG-B17-2's exception sweep: *negative* reads as a
    broad general negation, and *affirmative* reads as a separate, narrowly
    scoped, purpose-stated exception to it.
    """
    return (
        negative.recipient_scope == "unspecified"
        and affirmative.recipient_scope in ("named", "category")
        and bool(affirmative.purposes)
    )


def _pair_type(a: ContradictionClaimFacts, b: ContradictionClaimFacts) -> str:
    if a.document_id != b.document_id:
        return "CROSS_DOC"
    if a.language != b.language:
        return "CROSS_LANG"
    return "POLARITY"


def find_contradictions(
    claims: Sequence[ContradictionClaimFacts],
) -> list[ContradictionFinding]:
    """The rule-based candidate sweep. Every unordered pair is examined
    exactly once (`claims[i]` paired with `claims[j]` for `i < j`), in the
    given order — the caller (`tibyan.worker.stages`) is expected to pass
    claims already ordered by `(document_id, seq)` (their natural
    `core.claims` ordering), so results are deterministic and reproducible
    for the same input, matching this module's "no randomness" contract.
    """
    findings: list[ContradictionFinding] = []
    for i in range(len(claims)):
        for j in range(i + 1, len(claims)):
            a, b = claims[i], claims[j]
            if a.polarity == b.polarity:
                continue
            actions_overlap = a.actions & b.actions
            categories_overlap = a.data_categories & b.data_categories
            recipients_overlap = (
                a.recipient_types & b.recipient_types
                if a.recipient_types and b.recipient_types
                else frozenset()
            ) or (not a.recipient_types or not b.recipient_types)
            if not (actions_overlap and categories_overlap and recipients_overlap):
                continue
            if not _conditions_compatible(a.condition_type, b.condition_type):
                continue
            negative, affirmative = (a, b) if a.polarity == "negative" else (b, a)
            if _is_scoped_exception(negative, affirmative):
                continue
            findings.append(
                ContradictionFinding(
                    claim_a=a.claim_id,
                    claim_b=b.claim_id,
                    type=_pair_type(a, b),
                    method="rule",
                    detail={
                        "actions": sorted(actions_overlap),
                        "data_categories": sorted(categories_overlap),
                        "condition_a": a.condition_type,
                        "condition_b": b.condition_type,
                    },
                )
            )
    return findings


__all__ = [
    "CONTRADICTION_TYPES",
    "ContradictionClaimFacts",
    "ContradictionFinding",
    "find_contradictions",
]
