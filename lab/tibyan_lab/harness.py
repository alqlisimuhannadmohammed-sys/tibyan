"""الهرنس (Harness) — يُشغِّل كل ادعاء في كل سيناريو ضد الدوال الحقيقية في
`tibyan.domain` (`decide_forward`/`decide_reverse`/`derive_limitations`)
ويقارن الناتج بالحقيقة المرجعية المُعلَنة في `Scenario.expected`.

**إفصاح المسار (مطلوب صراحة في مهمة B6):** الحقائق السلوكية (`Phenomenon`)
التي يبنيها كل ملف `scenarios/s*.py` **مُركَّبة يدوياً**، لا ناتجة عن ماسح
حقيقي — `apps/scanner` لا يزال Stub (`tibyan_scanner.stub.scanner_identity`)
بلا أي قدرة التقاط فعلية بعد (B7). هذا الهرنس يُشغِّل **القسم من المسار
موجوداً فعلاً**: `tibyan.domain.predicates.evaluate_predicate` (الحقيقية) على
تلك الحقائق المُركَّبة، ثم `tibyan.domain.gates.decide_forward`/
`decide_reverse` (الحقيقية، غير المعدَّلة منذ B4) على ناتجها. لا محاكاة لمنطق
القرار نفسه في أي مكان من هذا الملف.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from tibyan.domain.gates import Decision, FwdFacts, RevFacts, decide_forward, decide_reverse
from tibyan.domain.limitations import LimitationInputs, ManifestFacts, derive_limitations
from tibyan_lab.scenario import ExpectedOutcome, LabClaim, Scenario


@dataclass(frozen=True)
class ClaimRunResult:
    scenario_id: str
    claim_id: str
    expected: ExpectedOutcome
    actual_kind: str  # "verdict" | "no_reverse_verdict" | "raised"
    actual_verdict: str | None = None
    actual_unmet: tuple[str, ...] = ()
    actual_ambiguity_basis: tuple[str, ...] = ()
    actual_exception_type: str | None = None
    actual_limitations: tuple[str, ...] = ()
    passed: bool = False
    detail: str = ""


def _limitations_for(decision: Decision, facts: FwdFacts | RevFacts) -> tuple[str, ...]:
    direction = "forward" if isinstance(facts, FwdFacts) else "reverse"
    verifiability = facts.verifiability if isinstance(facts, FwdFacts) else None
    inputs = LimitationInputs(
        direction=direction, unmet=frozenset(decision.unmet), verifiability=verifiability
    )
    manifest = ManifestFacts(mode="lab")
    return derive_limitations(inputs, manifest)


def run_claim(scenario: Scenario, claim: LabClaim) -> ClaimRunResult:
    expected = scenario.expected[claim.claim_id]
    thunk = scenario.build_facts()[claim.claim_id]

    try:
        facts = thunk()
    except Exception as exc:  # noqa: BLE001 — الرفض نفسه هو الناتج المتوقَّع المحتمل
        exc_type = type(exc).__name__
        passed = expected.kind == "raises" and expected.exception_type == exc_type
        detail = (
            f"رُفع {exc_type}: {exc}"
            if passed
            else (
                f"متوقَّع {expected.exception_type!r} (kind={expected.kind!r})، "
                f"رُفع {exc_type}: {exc}"
            )
        )
        return ClaimRunResult(
            scenario_id=scenario.scenario_id,
            claim_id=claim.claim_id,
            expected=expected,
            actual_kind="raised",
            actual_exception_type=exc_type,
            passed=passed,
            detail=detail,
        )

    if isinstance(facts, FwdFacts):
        decision = decide_forward(facts)
        limitations = _limitations_for(decision, facts)
        passed = (
            expected.kind == "verdict"
            and decision.verdict == expected.verdict
            and tuple(decision.unmet) == tuple(expected.unmet)
            and frozenset(decision.ambiguity_basis) == frozenset(expected.ambiguity_basis)
        )
        detail = (
            "" if passed else f"متوقَّع={expected} فعلي=(verdict={decision.verdict}, "
            f"unmet={decision.unmet}, ambiguity_basis={sorted(decision.ambiguity_basis)})"
        )
        return ClaimRunResult(
            scenario_id=scenario.scenario_id,
            claim_id=claim.claim_id,
            expected=expected,
            actual_kind="verdict",
            actual_verdict=decision.verdict,
            actual_unmet=decision.unmet,
            actual_ambiguity_basis=tuple(sorted(decision.ambiguity_basis)),
            actual_limitations=limitations,
            passed=passed,
            detail=detail,
        )

    if isinstance(facts, RevFacts):
        rev_decision = decide_reverse(facts)
        if rev_decision is None:
            passed = expected.kind == "no_reverse_verdict"
            detail = "" if passed else f"متوقَّع kind={expected.kind!r}، فعلياً لا حكم (None)"
            return ClaimRunResult(
                scenario_id=scenario.scenario_id,
                claim_id=claim.claim_id,
                expected=expected,
                actual_kind="no_reverse_verdict",
                passed=passed,
                detail=detail,
            )
        decision = rev_decision
        limitations = _limitations_for(decision, facts)
        passed = (
            expected.kind == "verdict"
            and decision.verdict == expected.verdict
            and tuple(decision.unmet) == tuple(expected.unmet)
            and frozenset(decision.ambiguity_basis) == frozenset(expected.ambiguity_basis)
        )
        detail = (
            "" if passed else f"متوقَّع={expected} فعلي=(verdict={decision.verdict}, "
            f"unmet={decision.unmet}, ambiguity_basis={sorted(decision.ambiguity_basis)})"
        )
        return ClaimRunResult(
            scenario_id=scenario.scenario_id,
            claim_id=claim.claim_id,
            expected=expected,
            actual_kind="verdict",
            actual_verdict=decision.verdict,
            actual_unmet=decision.unmet,
            actual_ambiguity_basis=tuple(sorted(decision.ambiguity_basis)),
            actual_limitations=limitations,
            passed=passed,
            detail=detail,
        )

    raise TypeError(f"build_facts()[{claim.claim_id!r}] أرجع نوعاً غير متوقَّع: {type(facts)!r}")


def run_scenario(scenario: Scenario) -> list[ClaimRunResult]:
    return [run_claim(scenario, claim) for claim in scenario.claims]


@dataclass(frozen=True)
class BatteryResult:
    results: tuple[ClaimRunResult, ...] = field(default_factory=tuple)

    @property
    def all_passed(self) -> bool:
        return all(r.passed for r in self.results)

    @property
    def failures(self) -> tuple[ClaimRunResult, ...]:
        return tuple(r for r in self.results if not r.passed)


def run_all(scenarios: tuple[Scenario, ...]) -> BatteryResult:
    results: list[ClaimRunResult] = []
    for scenario in scenarios:
        results.extend(run_scenario(scenario))
    return BatteryResult(results=tuple(results))


__all__ = ["BatteryResult", "ClaimRunResult", "run_all", "run_claim", "run_scenario"]
