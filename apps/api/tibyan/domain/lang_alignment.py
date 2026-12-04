"""POL-11: مواءمة النسختين العربية والإنجليزية ("نموذج مواءمة النسختين",
Analysis/Detailed Analysis 2.txt §3.10.5) — R3's first kickoff feature
(`doc/phases/R3-SCOPE.md`), catalogued `Analysis 1 §2.3` as "**فريد**"
(unique to تبيان, no prior-art origin named).

> وحدة المواءمة: **البند (Clause)**، لا الجملة. الخطوات مفهومياً: تقطيع إلى
> بنود ← استخراج مراسٍ متطابقة (أرقام، وأسماء، وفئات من القاموس) ← مواءمة
> دلالية ← تصنيف الفروق: OMISSION / POLARITY_FLIP / SCOPE_DIFF /
> QUALIFIER_DIFF / STYLE_ONLY (تُتجاهل). المخرج: ملاحظة (Observation) لا
> حكم. وإذا اختلفت النسختان في ادعاء يؤثر على حكم، يُعالج الادعاءان كلٌّ على
> حدة، ويُذكر الفرق في حدود الحكم.

Pure domain code: no I/O, no clock, no randomness, no framework import
(`domain-is-pure` import-linter contract — matches `tibyan.domain.
contradictions`/`tibyan.domain.regulatory` exactly).

**Engineering reading of "البند" + "مراسٍ متطابقة" (Analysis gives no
field-level algorithm, so the choice below is recorded, not invented beyond
it — `doc/DECISIONS.md#D-ENG-R3-POL11-1`):** the clause unit تبيان already
extracts per language is `core.claims` (one row per clause-level claim,
already carrying `language` ∈ {ar, en, mixed} since B2) — there is no
separate, unextracted "clause" representation to invent. The anchors named
("أرقام، وأسماء، وفئات من القاموس" — numbers, names, closed-dictionary
categories) map onto the closed vocabularies a claim already carries:
`claim_type` first (the strongest anchor — the same free-text claim-type
tag, `doc/DECISIONS.md#D-ENG-B2-4`), then the overlap of `actions ∪
data_categories ∪ recipient_types ∪ purposes` (all closed taxonomy codes,
I17) as the semantic-alignment tie-breaker among same-`claim_type`
candidates. A claim with no candidate sharing its `claim_type` falls back to
best overall overlap across every remaining candidate (never left
unmatched merely because its sibling language used a different informal
`claim_type` label for the same clause) — but a zero-overlap candidate is
never forced into a match: it is `OMISSION` instead, which is the correct,
conservative read of "بند موجود في لغة وغائب في الأخرى" (never report a
false pairing as a lesser difference).

**Why no match "quality" number ever appears in `LangDiffFinding`/`detail`
(I6):** the overlap-size tie-break used internally to pick the single best
candidate is discarded once a pair is chosen — nothing resembling a score,
rating, or confidence is computed or exposed by this module.

**`STYLE_ONLY` ("فرق صياغي فقط... يُتجاهل"):** `align_versions` still
classifies and returns it (so the 5-way taxonomy is itself fully testable
and auditable) — it is the caller's job (today: `tibyan.worker.stages.
_compute_and_insert_lang_diffs`) to never persist it as an Observation,
matching "تُتجاهل" literally ("ignored", not "hidden error").

**Known, disclosed gap (not built this phase, `doc/OPEN_QUESTIONS.md`):**
the spec's second sentence — "وإذا اختلفت النسختان في ادعاء يؤثر على حكم...
يُذكر الفرق في حدود الحكم" — would thread a `LangDiffFinding` into the
affected claim's verdict `limitations` list. `ref.taxonomy_terms
(kind='limitation')` (`packages/schemas/src/schema/taxonomy/
limitation-codes.schema.json`, version 1.1, I17 closed) has no existing code
naming "the sibling-language version disagrees with this claim" — inventing
one here would violate I17 ("لا اختراع أكواد")/I12's banned-phrase
discipline's sibling rule against unlisted codes entering a judgment-facing
column. Logged as an open question requiring a owner-approved taxonomy
version bump, not fabricated silently. This module's real, wired output
today is the Observation (`LANG_DIFF`) path only.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

LANG_DIFF_TYPES: frozenset[str] = frozenset(
    {"OMISSION", "POLARITY_FLIP", "SCOPE_DIFF", "QUALIFIER_DIFF", "STYLE_ONLY"}
)


@dataclass(frozen=True)
class LangClaimFacts:
    """The smallest per-claim fact set `align_versions` needs — every field
    name matches a real `core.claims` column (`apps/api/migrations/sql/
    0002_core.sql`), so the worker can build this straight from a SQL row
    with no extra mapping layer (same discipline as `tibyan.domain.
    contradictions.ContradictionClaimFacts`).
    """

    claim_id: str
    document_id: str
    language: str  # ar | en | mixed — caller filters to ar/en before calling
    claim_type: str
    polarity: str  # negative | affirmative
    condition_type: str
    has_exceptions: bool
    actions: frozenset[str] = field(default_factory=frozenset)
    data_categories: frozenset[str] = field(default_factory=frozenset)
    recipient_types: frozenset[str] = field(default_factory=frozenset)
    purposes: frozenset[str] = field(default_factory=frozenset)

    def _anchor(self) -> frozenset[str]:
        return self.actions | self.data_categories | self.recipient_types | self.purposes


@dataclass(frozen=True)
class LangDiffFinding:
    diff_type: str
    claim_ar: str | None  # claim_id, present unless the clause is EN-only
    claim_en: str | None  # claim_id, present unless the clause is AR-only
    detail: dict[str, object]

    def __post_init__(self) -> None:
        if self.diff_type not in LANG_DIFF_TYPES:
            raise ValueError(f"{self.diff_type!r} is not one of {sorted(LANG_DIFF_TYPES)}")
        if self.claim_ar is None and self.claim_en is None:
            raise ValueError("a finding must name at least one claim")
        if self.diff_type == "OMISSION" and self.claim_ar is not None and self.claim_en is not None:
            raise ValueError("OMISSION names exactly one side, never a matched pair")


def _best_match(
    claim: LangClaimFacts, candidates: Sequence[LangClaimFacts]
) -> LangClaimFacts | None:
    """Greedy best-anchor-overlap match (Analysis's "مراسٍ متطابقة"),
    preferring same-`claim_type` candidates first. Deterministic: ties break
    by the candidates' given order (never randomness, matching this
    module's pure-domain contract).
    """
    same_type = [c for c in candidates if c.claim_type == claim.claim_type]
    pool = same_type or list(candidates)
    best: LangClaimFacts | None = None
    best_overlap = 0
    anchor = claim._anchor()
    for candidate in pool:
        overlap = len(anchor & candidate._anchor())
        if overlap > best_overlap:
            best = candidate
            best_overlap = overlap
    return best if best_overlap > 0 else None


def _classify_pair(ar: LangClaimFacts, en: LangClaimFacts) -> str:
    if ar.polarity != en.polarity:
        return "POLARITY_FLIP"
    if ar.data_categories != en.data_categories or ar.recipient_types != en.recipient_types:
        return "SCOPE_DIFF"
    if ar.condition_type != en.condition_type or ar.has_exceptions != en.has_exceptions:
        return "QUALIFIER_DIFF"
    return "STYLE_ONLY"


def align_versions(
    ar_claims: Sequence[LangClaimFacts], en_claims: Sequence[LangClaimFacts]
) -> list[LangDiffFinding]:
    """Analysis 2 §3.10.5's full pipeline in one pure call: anchor-match
    every ar clause against the remaining (not-yet-matched) en clauses,
    classify each matched pair, then report every still-unmatched clause on
    either side as `OMISSION`. Order is deterministic (`ar_claims` order,
    then leftover `en_claims` order) — never a set, never randomness.
    """
    remaining_en = list(en_claims)
    findings: list[LangDiffFinding] = []
    matched_en_ids: set[str] = set()

    for ar in ar_claims:
        match = _best_match(ar, [c for c in remaining_en if c.claim_id not in matched_en_ids])
        if match is None:
            findings.append(
                LangDiffFinding(
                    diff_type="OMISSION",
                    claim_ar=ar.claim_id,
                    claim_en=None,
                    detail={"claim_type": ar.claim_type, "missing_in": "en"},
                )
            )
            continue
        matched_en_ids.add(match.claim_id)
        diff_type = _classify_pair(ar, match)
        findings.append(
            LangDiffFinding(
                diff_type=diff_type,
                claim_ar=ar.claim_id,
                claim_en=match.claim_id,
                detail={
                    "claim_type_ar": ar.claim_type,
                    "claim_type_en": match.claim_type,
                    "polarity_ar": ar.polarity,
                    "polarity_en": match.polarity,
                    "data_categories_ar": sorted(ar.data_categories),
                    "data_categories_en": sorted(match.data_categories),
                    "recipient_types_ar": sorted(ar.recipient_types),
                    "recipient_types_en": sorted(match.recipient_types),
                    "condition_type_ar": ar.condition_type,
                    "condition_type_en": match.condition_type,
                },
            )
        )

    for en in remaining_en:
        if en.claim_id in matched_en_ids:
            continue
        findings.append(
            LangDiffFinding(
                diff_type="OMISSION",
                claim_ar=None,
                claim_en=en.claim_id,
                detail={"claim_type": en.claim_type, "missing_in": "ar"},
            )
        )

    return findings


def reportable_findings(findings: Sequence[LangDiffFinding]) -> list[LangDiffFinding]:
    """`STYLE_ONLY` is classified but "تُتجاهل" (ignored) — never persisted
    as an Observation. Every other type (`OMISSION`/`POLARITY_FLIP`/
    `SCOPE_DIFF`/`QUALIFIER_DIFF`) is reportable.
    """
    return [f for f in findings if f.diff_type != "STYLE_ONLY"]


__all__ = [
    "LANG_DIFF_TYPES",
    "LangClaimFacts",
    "LangDiffFinding",
    "align_versions",
    "reportable_findings",
]
