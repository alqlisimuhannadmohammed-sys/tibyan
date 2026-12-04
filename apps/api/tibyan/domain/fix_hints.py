"""REG-05 ("ملاحظات إصلاح للمطورين" / Fix Hints) — R3's third kickoff
feature (`doc/phases/R3-SCOPE.md#B26`), catalogued `Analysis 1 §2.3` as
"**فكرة جديدة**", surface `W` (web-only, developer-facing).

**What Analysis actually specifies (there is no §-numbered "final
definition" section for REG-05 the way MAT-07 has §3.14 — this module's
scope is deliberately narrow, matching exactly what is literally written,
never extrapolated beyond it):**

- The catalog entry itself (`Analysis/Detailed Analysis 1.txt` §ز, REG-05
  row) gives only the feature name + "Fix Hints" gloss.
- The one concrete worked example, with an actual template string, is
  `Analysis/Preliminary analysis.txt` §11 ("الأفكار الجانبية والميزات
  المضافة"): **"الوسم X أُطلق قبل الموافقة؛ اضبط وضع الموافقة (Consent
  Mode) أو أخّر التحميل."**
- The same pattern recurs as a named persona need (`Analysis/Detailed
  Analysis 1.txt` §persona table, "مطوّر / مسؤول تسويق رقمي": "التأكد أن
  الوسوم لا تُطلق قبل الموافقة" / job-to-be-done "حالات الموافقة ومقارنتها
  وتلميحات الإصلاح") and as a worked gate scenario (`Analysis/Detailed
  Analysis 5.txt` line 632: "2 | يرسل معرّفاً قبل الموافقة |
  `direct_contradiction` (كيان اصطناعي موثّق، مستوى 2، جلسات متعددة)").

Put together, these three passages describe exactly ONE concrete,
literal-template fix-hint pattern: a `direct_contradiction` verdict whose
claim denies sending an identifier to a recipient before consent
(`P.NO_CONN_BEFORE_CONSENT` — the only `ref.predicate_specs` row Analysis 4
§5.3هـ assigns to exactly this scenario, `tibyan.domain.predicates.
IMPLEMENTED_PREDICATES`). No other fix-hint pattern anywhere in Analysis has
an actual template string to reproduce — inventing one here would violate
I17/I3's "لا تخترع" discipline the same way a fabricated `legal_refs` row
would. The owner-decision posture is therefore: build the one real pattern,
disclose that it is the only one, never guess at the rest
(`doc/OPEN_QUESTIONS.md`).

**Closed-vocabulary engineering reading (`doc/DECISIONS.md#D-ENG-R3-REG05-1`,
mirrors B25's own `tibyan.domain.lang_alignment.LANG_DIFF_TYPES`
precedent exactly):** `FIX_HINT_CATEGORIES` is a plain frozenset validated
by `FixHint.__post_init__`, not a new `ref.taxonomy_terms` kind/schema file.
Like `LangDiffFinding.diff_type`, `FixHint.category` lives inside an
Observation's own free-form `payload` JSONB — I18 already exempts that
field from the judgment-facing closed-dictionary machinery I17 targets
(`claim_type`/`predicate`/`legal_ref`/`limitation` *columns*). Today's set
has exactly one member because exactly one concrete fix-hint pattern has a
literal Analysis template; adding a second member needs its own literal
template from Analysis/owner, never invented here.

Pure domain code: no I/O, no clock, no randomness, no framework import
(`domain-is-pure` import-linter contract).
"""

from __future__ import annotations

from dataclasses import dataclass

# The ONE predicate this module recognizes — see module docstring for why
# no other `IMPLEMENTED_PREDICATES` member has a literal fix-hint template.
IDENTIFIER_BEFORE_CONSENT_PREDICATE = "P.NO_CONN_BEFORE_CONSENT"

FIX_HINT_CATEGORIES: frozenset[str] = frozenset({"IDENTIFIER_BEFORE_CONSENT"})

# Reproduced literally from `Analysis/Preliminary analysis.txt` §11
# ("الوسم X أُطلق قبل الموافقة؛ اضبط وضع الموافقة (Consent Mode) أو أخّر
# التحميل") — "X" is filled with the real matched entity's own label when
# one is known (never invented), and degrades to a generic, still-accurate
# noun phrase when no entity is linked yet (disclosed gap, not fabricated
# attribution — see `tibyan.worker.stages._compute_and_insert_fix_hints`).
_IDENTIFIER_BEFORE_CONSENT_TEMPLATE_NAMED = (
    "الوسم المرتبط بـ{entity_label} أُطلق قبل الموافقة؛ اضبط وضع الموافقة "
    "(Consent Mode) أو أخّر التحميل حتى تُعطى الموافقة."
)
_IDENTIFIER_BEFORE_CONSENT_TEMPLATE_GENERIC = (
    "الوسم المرتبط بهذا الحكم أُطلق قبل الموافقة؛ اضبط وضع الموافقة "
    "(Consent Mode) أو أخّر التحميل حتى تُعطى الموافقة."
)


@dataclass(frozen=True)
class FixHintCandidateFact:
    """One `core.verdicts` row (forward direction only) joined with its
    claim's first predicate — every field name matches a real column
    already read by `run_gate` (`tibyan.worker.stages`).
    """

    verdict_id: str
    claim_id: str
    predicate_id: str
    verdict: str  # ref.verdict_kind


@dataclass(frozen=True)
class FixHint:
    category: str
    verdict_id: str
    claim_id: str
    hint_ar: str

    def __post_init__(self) -> None:
        if self.category not in FIX_HINT_CATEGORIES:
            raise ValueError(f"{self.category!r} is not one of {sorted(FIX_HINT_CATEGORIES)}")


def generate_fix_hint(
    fact: FixHintCandidateFact, *, entity_label: str | None
) -> FixHint | None:
    """`None` unless the verdict is a real `direct_contradiction` on the
    one recognized predicate. `entity_label` is the caller's own,
    already-resolved real entity label (`core.audit_entities`/`ref.
    entities`, never invented here) — `None` when no entity is linked yet
    for this audit, in which case the hint still fires but names no
    specific tag (honest degrade, not a fabricated attribution).
    """
    if fact.verdict != "direct_contradiction":
        return None
    if fact.predicate_id != IDENTIFIER_BEFORE_CONSENT_PREDICATE:
        return None
    hint_ar = (
        _IDENTIFIER_BEFORE_CONSENT_TEMPLATE_NAMED.format(entity_label=entity_label)
        if entity_label
        else _IDENTIFIER_BEFORE_CONSENT_TEMPLATE_GENERIC
    )
    return FixHint(
        category="IDENTIFIER_BEFORE_CONSENT",
        verdict_id=fact.verdict_id,
        claim_id=fact.claim_id,
        hint_ar=hint_ar,
    )


__all__ = [
    "FIX_HINT_CATEGORIES",
    "IDENTIFIER_BEFORE_CONSENT_PREDICATE",
    "FixHint",
    "FixHintCandidateFact",
    "generate_fix_hint",
]
