"""The six-verdict gate — `decide_forward` / `decide_reverse` — copied as
literally as a typed, testable Python module allows from the adopted
specification in Analysis/Detailed Analysis 5.txt §6.6/§6.8 ("الكود أدناه
مواصفة، وهو الصيغة المعتمدة لمنطق القرار" — "the code below is a
specification, the adopted form of the decision logic"), with every
correction C1-C12 (Analysis 4 §5.14 for C1-C6, Analysis 5 §6.13 for C7-C12)
already folded into the facts/constraints below rather than bolted on
afterward, matching how B3 built the matching `core.verdicts` CHECK
constraints (`apps/api/migrations/sql/0002_core.sql`).

Pure domain code: no I/O, no clock, no randomness, no framework import (G6
"الحكم دالة نقية") — enforced by the `domain-is-pure` import-linter contract.

This module's output is designed to be inserted into `core.verdicts`
unmodified via `to_gate_record()` — the `g_*` field names below are exactly
the `core.verdicts` column names, and the acceptance test
(`apps/api/tests/db/test_gate_db_roundtrip.py`) round-trips real scenarios
through a real PostgreSQL to prove it.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any

from tibyan.domain.verdict_gate import is_closed_verdict


class InvariantError(RuntimeError):
    """Raised when a `FactSheet`/`Decision` invariant the gate requires is
    violated by the caller (G5 "لا إحجام بلا سبب", not a possible real-world
    state the gate should silently tolerate).
    """


class Ceiling(IntEnum):
    """`ref.verdict_ceiling` order (Analysis 5 §6.2: "محور التناقض مرتّب:
    insufficient < potential < direct"). The `IntEnum` value IS the sort
    order PT-2 (monotonicity) is checked against.
    """

    INSUFFICIENT = 0
    POTENTIAL = 1
    DIRECT = 2

    @property
    def db_value(self) -> str:
        return self.name.lower()


# §6.6's own fixed `unmet` ordering (G4: full explanation, stable order) —
# matches `taxonomy/unmet-condition-codes.schema.json`'s 11 codes exactly.
UNMET_ORDER: tuple[str, ...] = (
    "quote_fuzzy_located",
    "level_below_required",
    "entity_below_documented",
    "condition_not_satisfied",
    "possible_exception_in_section",
    "exception_unverifiable",
    "single_run",
    "purpose_not_provable",
    "llm_disagreement",
    "llm_unavailable",
    "verifiability_class_c_d",
)


def order(unmet: Iterable[str]) -> tuple[str, ...]:
    """Deduplicate and sort `unmet` codes into the fixed `UNMET_ORDER`
    (unrecognised codes — which should never occur given the closed
    taxonomy — sort last, never silently dropped).
    """
    seen: dict[str, None] = {}
    for code in unmet:
        seen.setdefault(code, None)
    return tuple(
        sorted(seen, key=lambda c: UNMET_ORDER.index(c) if c in UNMET_ORDER else len(UNMET_ORDER))
    )


def require(condition: object, message: str) -> None:
    if not condition:
        raise InvariantError(message)


@dataclass(frozen=True)
class ExceptionSweep:
    """§6.5.2's exception sweep result. `kinds` is restricted to the two
    unmet codes an unresolved exception can ever produce — a `named_match`
    (which rules the exception IN, i.e. `ruled_out=True`) never appears here.
    """

    ruled_out: bool
    kinds: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        allowed = {"possible_exception_in_section", "exception_unverifiable"}
        if not self.kinds <= allowed:
            raise InvariantError(
                f"ExceptionSweep.kinds must be a subset of {allowed}, got {self.kinds}"
            )

    def unmet_codes(self) -> list[str]:
        if self.ruled_out:
            return []
        return list(self.kinds) if self.kinds else ["possible_exception_in_section"]


@dataclass(frozen=True)
class LlmResult:
    """§6.3.3's registered model output. `ceiling` is the already-combined
    `min(run1, run2)` per Q2 (two independent runs, minimum taken) — this
    module never calls a model itself (G6).
    """

    valid: bool
    relation: str | None = None
    ceiling: Ceiling | None = None


_NEUTRAL_LLM = LlmResult(valid=False)


@dataclass(frozen=True)
class FwdFacts:
    """The forward-direction `FactSheet` (Analysis 5 §6.3), restricted to
    the fields `decide_forward` itself reads. I4 is enforced structurally
    here, not just by convention: `entity_conf` only accepts the four
    `ref.entity_conf` values, and every branch that checks it does so
    against the literal `("documented", "verified")` tuple — there is no
    code path in this module that can treat `inferred`/`unknown` as
    sufficient, by construction.
    """

    verifiability: str  # A | B | C | D
    predicate_id: str | None
    polarity: str  # negative | affirmative
    relation: str  # CONTRADICTS | COVERED_BY | UNRELATED | INDETERMINATE
    quote_verified: bool
    quote_method: str  # exact | normalized_exact | fuzzy_located
    required_level: int | None  # 1-3, or None if the predicate has no spec row
    max_level: int | None  # 0-3, or None = client_blocked / no evidence
    entity_conf: str  # unknown | inferred | documented | verified
    condition_satisfied: bool | None
    exceptions: ExceptionSweep
    runs_reproduced: int
    purpose_bound: bool
    purpose_attr: int | None  # PA0-PA2 (None treated as PA0)
    defeating_vagueness: bool
    internal_contradiction: bool
    states_complete: bool
    min_state_runs: int
    indeterminate_reasons: frozenset[str] = field(default_factory=frozenset)
    llm: LlmResult = _NEUTRAL_LLM


@dataclass(frozen=True)
class RevFacts:
    """The reverse-direction `FactSheet` (Analysis 5 §6.8)."""

    entity_conf: str
    max_level: int | None
    disclosure_expected: bool
    runs_reproduced: int
    cover: str  # explicit | vague | none


@dataclass(frozen=True)
class Decision:
    verdict: str
    rule_ceiling: Ceiling
    unmet: tuple[str, ...] = ()
    ambiguity_basis: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        require(
            is_closed_verdict(self.verdict),
            f"{self.verdict!r} is not one of the six closed verdicts (I6)",
        )


# ---------------------------------------------------------------------------
# Forward direction
# ---------------------------------------------------------------------------


def decide_forward(f: FwdFacts) -> Decision:
    # E1: not observable at all (verifiability C/D, or no testable predicate)
    # — I13's hard early return. No branch below this point can ever be
    # reached by a class-C/D claim, by construction, not by a later filter.
    if f.verifiability in ("C", "D") or f.predicate_id == "P.NONE_TESTABLE":
        return _non_observable(f)
    # E2: wording that defeats the test entirely (§6.5.6).
    if f.defeating_vagueness:
        force = frozenset({"AB.VAGUE_WORDING"})
        return _ambiguous(unmet=(), basis=_text_basis(f, force=force))
    if f.relation == "CONTRADICTS":
        return _contradiction(f)
    if f.relation in ("COVERED_BY", "UNRELATED"):
        return _agreement(f)
    if f.relation == "INDETERMINATE":
        require(
            f.indeterminate_reasons,
            "INDETERMINATE relation requires >=1 indeterminate_reasons (G5)",
        )
        return Decision(
            "insufficient_evidence", Ceiling.INSUFFICIENT, unmet=order(f.indeterminate_reasons)
        )
    raise InvariantError(f"unknown relation {f.relation!r}")


def _text_basis(f: FwdFacts, force: frozenset[str] = frozenset()) -> frozenset[str]:
    basis = set(force)
    if f.internal_contradiction:
        basis.add("AB.INTERNAL_CONTRADICTION")
    return frozenset(basis)


def _ambiguous(*, unmet: Iterable[str], basis: frozenset[str]) -> Decision:
    return Decision(
        "ambiguous_disclosure", Ceiling.INSUFFICIENT, unmet=order(unmet), ambiguity_basis=basis
    )


def _non_observable(f: FwdFacts) -> Decision:
    basis = _text_basis(f)
    if basis:
        return _ambiguous(unmet=["verifiability_class_c_d"], basis=basis)
    return Decision(
        "insufficient_evidence", Ceiling.INSUFFICIENT, unmet=order(["verifiability_class_c_d"])
    )


def _contradiction(f: FwdFacts) -> Decision:
    # Gate P — the minimum conditions for ANY "potential" verdict (C2+C3+C4).
    p_fail: list[str] = []
    if f.max_level is None or f.required_level is None or f.max_level < f.required_level:
        p_fail.append("level_below_required")
    if f.entity_conf not in ("documented", "verified"):
        p_fail.append("entity_below_documented")
    if f.condition_satisfied is not True:
        p_fail.append("condition_not_satisfied")

    # Gate D — the additional conditions for "direct" (C5 + I16 + MAT-06).
    d_fail: list[str] = []
    if f.quote_method not in ("exact", "normalized_exact"):
        d_fail.append("quote_fuzzy_located")
    d_fail += f.exceptions.unmet_codes()
    if f.runs_reproduced < 2:
        d_fail.append("single_run")
    if f.purpose_bound and (f.purpose_attr or 0) != 2:
        d_fail.append("purpose_not_provable")

    if p_fail:
        # C2: no `potential_inconsistency` without P succeeding first.
        return Decision("insufficient_evidence", Ceiling.INSUFFICIENT, unmet=order(p_fail + d_fail))

    rule = Ceiling.DIRECT if not d_fail else Ceiling.POTENTIAL
    llm_fail = _llm_unmet(f.llm) if rule is Ceiling.DIRECT else []
    if rule is Ceiling.DIRECT and not llm_fail:
        return Decision("direct_contradiction", rule, unmet=())
    return Decision("potential_inconsistency", rule, unmet=order(d_fail + llm_fail))


def _llm_unmet(llm: LlmResult) -> list[str]:
    if not llm.valid:
        return ["llm_unavailable"]
    if llm.relation != "CONTRADICTS" or llm.ceiling != Ceiling.DIRECT:
        return ["llm_disagreement"]
    return []


def _agreement(f: FwdFacts) -> Decision:
    if f.internal_contradiction:
        return _ambiguous(unmet=(), basis=frozenset({"AB.INTERNAL_CONTRADICTION"}))
    unmet: list[str] = []
    if f.relation == "UNRELATED" and f.polarity == "affirmative":
        unmet.append("level_below_required")
    if f.condition_satisfied is not True or f.states_complete is not True:
        unmet.append("condition_not_satisfied")
    if f.min_state_runs < 2:
        unmet.append("single_run")
    if f.llm.valid and f.llm.relation == "CONTRADICTS":
        unmet.append("llm_disagreement")
    verdict = "consistent" if not unmet else "insufficient_evidence"
    return Decision(verdict, Ceiling.INSUFFICIENT, unmet=order(unmet))


# ---------------------------------------------------------------------------
# Reverse direction
# ---------------------------------------------------------------------------


def decide_reverse(r: RevFacts) -> Decision | None:
    if r.entity_conf not in ("documented", "verified"):  # I4
        return None
    if r.max_level is None or r.max_level < 1:
        return None
    if not (r.disclosure_expected or r.max_level >= 2):
        return None
    if r.runs_reproduced < 2:
        return None
    if r.cover == "explicit":
        return None
    if r.cover == "vague":
        return Decision(
            "ambiguous_disclosure",
            Ceiling.INSUFFICIENT,
            ambiguity_basis=frozenset({"AB.VAGUE_COVER"}),
        )
    if r.cover == "none":
        return Decision("missing_disclosure", Ceiling.INSUFFICIENT)
    raise InvariantError(f"unknown cover status {r.cover!r}")


# ---------------------------------------------------------------------------
# `core.verdicts` record assembly — the pure-function-output-to-DB-row
# mapping the B4 acceptance criterion round-trips against a real PostgreSQL.
# ---------------------------------------------------------------------------


def to_forward_gate_record(
    f: FwdFacts, decision: Decision, *, llm_proposed: Ceiling | None
) -> dict[str, Any]:
    """Build the `g_*`/`verdict`/`ceiling`/`unmet_conditions`/`ambiguity_basis`
    fields of a `core.verdicts` row for a forward-direction decision. Every
    key here is a literal `core.verdicts` column name
    (`apps/api/migrations/sql/0002_core.sql`).
    """
    return {
        "direction": "forward",
        "verdict": decision.verdict,
        "ceiling": decision.rule_ceiling.db_value,
        "llm_proposed": llm_proposed.db_value if llm_proposed is not None else None,
        "g_relation": f.relation,
        "g_quote_verified": f.quote_verified,
        "g_quote_method": f.quote_method,
        "g_required_level": f.required_level,
        "g_max_evidence_level": f.max_level,
        "g_entity_confidence": f.entity_conf,
        "g_condition_satisfied": f.condition_satisfied,
        "g_exceptions_ruled_out": f.exceptions.ruled_out,
        "g_runs_reproduced": f.runs_reproduced,
        "g_purpose_bound": f.purpose_bound,
        "g_purpose_attribution": f.purpose_attr,
        "g_verifiability": f.verifiability,
        "g_states_complete": f.states_complete,
        "g_min_state_runs": f.min_state_runs,
        "unmet_conditions": list(decision.unmet),
        "ambiguity_basis": sorted(decision.ambiguity_basis),
    }


def to_reverse_gate_record(r: RevFacts, decision: Decision) -> dict[str, Any]:
    return {
        "direction": "reverse",
        "verdict": decision.verdict,
        "ceiling": decision.rule_ceiling.db_value,
        "llm_proposed": None,
        "g_entity_confidence": r.entity_conf,
        "g_max_evidence_level": r.max_level,
        "g_disclosure_expected": r.disclosure_expected,
        "g_runs_reproduced": r.runs_reproduced,
        "g_cover_status": r.cover,
        "unmet_conditions": list(decision.unmet),
        "ambiguity_basis": sorted(decision.ambiguity_basis),
    }


__all__ = [
    "Ceiling",
    "Decision",
    "ExceptionSweep",
    "FwdFacts",
    "InvariantError",
    "LlmResult",
    "RevFacts",
    "UNMET_ORDER",
    "decide_forward",
    "decide_reverse",
    "order",
    "require",
    "to_forward_gate_record",
    "to_reverse_gate_record",
]
