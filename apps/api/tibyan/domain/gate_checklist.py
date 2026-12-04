"""C17 (Analysis 6 §9.1/§7.7.2): "`gate_checklist[]` المولَّد خادمياً" —
the per-condition ✔/✘/"لا ينطبق" rows `apps/web`'s `GateChecklist.tsx`
(B10) was built to render but that, until this phase, no server endpoint
ever computed (`doc/OPEN_QUESTIONS.md#42`: the `/report` route served only
raw `unmet_conditions`/`limitations` codes, not a condition-by-condition
breakdown). This module reduces one `core.verdicts` row's already-stored
`g_*` gate facts (`tibyan.domain.gates.to_forward_gate_record`/
`to_reverse_gate_record`'s own column set) into that checklist — pure,
read-only re-derivation of what the SQL `i1_direct`/`potential_gate`/
`consistent_gate`/`missing_gate` CHECK constraints already enforce
(`apps/api/migrations/sql/0002_core.sql`), never a second source of truth
for whether a verdict is valid (the DB CHECK remains the only enforcer).

`satisfied` is `True`/`False`/`None` ("لا ينطبق" — this condition is not
part of the gate this verdict's `direction`/`verdict` kind actually needed,
e.g. purpose-attribution for a claim that is not `purpose_bound`).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GateFactsForChecklist:
    """The subset of a `core.verdicts` row this module reads — field names
    match the `g_*` columns 1:1 (see `0002_core.sql`), so a caller can build
    this directly from a `SELECT g_*, direction, ... FROM core.verdicts` row.
    """

    direction: str  # forward | reverse
    relation: str | None = None
    quote_method: str | None = None
    required_level: int | None = None
    max_evidence_level: int | None = None
    entity_confidence: str | None = None
    condition_satisfied: bool | None = None
    exceptions_ruled_out: bool | None = None
    runs_reproduced: int | None = None
    purpose_bound: bool | None = None
    purpose_attribution: int | None = None
    verifiability: str | None = None
    disclosure_expected: bool | None = None
    cover_status: str | None = None


@dataclass(frozen=True)
class GateConditionCheck:
    code: str
    label_ar: str
    satisfied: bool | None  # None = لا ينطبق


def build_gate_checklist(f: GateFactsForChecklist) -> tuple[GateConditionCheck, ...]:
    rows: list[GateConditionCheck] = []

    def add(code: str, label_ar: str, satisfied: bool | None) -> None:
        rows.append(GateConditionCheck(code=code, label_ar=label_ar, satisfied=satisfied))

    if f.direction == "forward":
        add(
            "G.VERIFIABLE",
            "الادعاء قابل للتحقق تقنياً (فئة A أو B)",
            None if f.verifiability is None else f.verifiability in ("A", "B"),
        )
        add(
            "G.RELATION_CONTRADICTS",
            "رُصد ما يناقض الادعاء فعلياً",
            None if f.relation is None else f.relation == "CONTRADICTS",
        )
        add(
            "G.LEVEL_SUFFICIENT",
            "بلغ مستوى الدليل المطلوب لهذا المحمول",
            None
            if f.max_evidence_level is None or f.required_level is None
            else f.max_evidence_level >= f.required_level,
        )
        add(
            "G.ENTITY_DOCUMENTED",
            "الجهة موثَّقة الهوية على الأقل",
            None
            if f.entity_confidence is None
            else f.entity_confidence in ("documented", "verified"),
        )
        add("G.CONDITION_SATISFIED", "شرط الادعاء (مثل الموافقة) محقَّق فعلاً", f.condition_satisfied)
        quote_exact = f.quote_method in ("exact", "normalized_exact")
        add("G.QUOTE_EXACT", "الاقتباس مطابق حرفياً للنص المخزَّن", quote_exact)
        add("G.EXCEPTIONS_RULED_OUT", "لا استثناء غير محسوم في نص السياسة", f.exceptions_ruled_out)
        add(
            "G.RUNS_REPRODUCED",
            "تكرر الرصد في جلستين مستقلتين على الأقل",
            None if f.runs_reproduced is None else f.runs_reproduced >= 2,
        )
        if f.purpose_bound:
            add(
                "G.PURPOSE_ATTRIBUTED",
                "الغرض محدَّد بدقة كافية (PA2)",
                f.purpose_attribution == 2,
            )
        else:
            add("G.PURPOSE_ATTRIBUTED", "الغرض محدَّد بدقة كافية (PA2)", None)
    else:  # reverse (MAT-08)
        add(
            "G.ENTITY_DOCUMENTED",
            "الجهة موثَّقة الهوية على الأقل",
            None
            if f.entity_confidence is None
            else f.entity_confidence in ("documented", "verified"),
        )
        add(
            "G.LEVEL_OR_EXPECTED",
            "دليل كافٍ، أو إفصاح متوقَّع لهذه الفئة أصلاً",
            None
            if f.max_evidence_level is None
            else bool(f.disclosure_expected) or f.max_evidence_level >= 2,
        )
        add(
            "G.RUNS_REPRODUCED",
            "تكرر الرصد في جلستين مستقلتين على الأقل",
            None if f.runs_reproduced is None else f.runs_reproduced >= 2,
        )
        add(
            "G.COVER_ABSENT",
            "لا يوجد في الوثائق المفحوصة ما يفصح عن هذه الجهة",
            None if f.cover_status is None else f.cover_status == "none",
        )

    return tuple(rows)


__all__ = ["GateConditionCheck", "GateFactsForChecklist", "build_gate_checklist"]
