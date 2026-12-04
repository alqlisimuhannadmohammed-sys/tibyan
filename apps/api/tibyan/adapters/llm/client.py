"""`LLMClient` — the one object that turns "ask the model" into
`tibyan.domain.gates.LlmResult`, the type `decide_forward` actually
consumes. This is the ONLY place in B5 that ever constructs a `Ceiling`
value from provider activity, and it is written so that is provably safe:

    ceiling = deterministic_ceiling if <model agrees> else None

`deterministic_ceiling` is a parameter the CALLER passes in — the ceiling
the pure deterministic gate logic in `tibyan.domain.gates` already computed
*before* consulting the model (Analysis 5 §6.13 Q2: the model is asked at
all only when that deterministic ceiling is already DIRECT). There is no
branch anywhere below, in this module, that can assign a `Ceiling` value
the caller did not already hand in — so even a provider that lies outright
("yes, definitely CONTRADICTS, definitely direct!") can only ever cause
`assess_match` to return the SAME ceiling the deterministic rules already
reached, never a higher one. `tests/adapters/llm/test_client_never_raises.py`
proves this behaviourally (a lying FakeLLMProvider, every `Ceiling` value),
and `tests/ports/test_llm_structural_contract.py` proves the *type* half
(no field anywhere upstream of this function can carry an independent
`Ceiling`/verdict/legal-citation value at all).

Q2's "two independent runs, minimum taken" (`llm_ceiling = min(run1, run2)`)
is reinterpreted here as an *agreement* rule rather than a literal minimum,
because `LlmRunOutcome` has no per-run ceiling value to take a minimum OF
(see `tibyan.ports.llm` module docstring for why that field does not
exist). Two runs must independently return the same non-None relation for
the combined result to be `valid=True`; any disagreement, timeout, or
invalid run collapses to `valid=False` — which downstream
(`gates._llm_unmet`) is already treated as "the model did not confirm",
exactly like a literal minimum would be once one run proposes anything
lower than DIRECT. This is a conservative reinterpretation of the Analysis
spec, logged at `doc/DECISIONS.md#D-ENG-B5-2` and flagged at
`doc/OPEN_QUESTIONS.md` for owner confirmation — the most conservative
reading (model can only lower/confirm, never raise) was chosen throughout,
per this phase's own instructions.

Caching: per Q2 ("مرتان (يتجاوز التخزين المؤقت) فقط حين rule_ceiling =
DIRECT" — twice, bypassing the cache, only when rule_ceiling is DIRECT; once
otherwise), the cache is used for the single-run (non-DIRECT) path and
bypassed entirely for both runs of the DIRECT double-run path, so the two
runs are genuinely independent samples, never a cache hit pretending to be
a second run.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from tibyan.adapters.llm.fallback import FallbackLLMClient
from tibyan.domain.gates import Ceiling, LlmResult
from tibyan.ports.llm import (
    LlmExtractClaimsOutcome,
    LlmExtractClaimsRequest,
    LlmMatchRequest,
    LlmRunOutcome,
)


def _cache_key(request: LlmMatchRequest) -> str:
    digest = hashlib.sha256()
    for part in (
        request.claim_quote,
        request.behavior_summary,
        request.predicate_id or "",
        ",".join(sorted(request.allowed_relations)),
        request.language,
    ):
        digest.update(part.encode("utf-8"))
        digest.update(b"\x00")
    return digest.hexdigest()


def _extraction_cache_key(request: LlmExtractClaimsRequest) -> str:
    digest = hashlib.sha256()
    for part in (request.segment_text, request.language_hint, "|".join(request.section_path)):
        digest.update(part.encode("utf-8"))
        digest.update(b"\x00")
    return digest.hexdigest()


@dataclass(frozen=True)
class _Combined:
    valid: bool
    relation: str | None


def _combine_runs(outcomes: list[LlmRunOutcome]) -> _Combined:
    if not outcomes:
        return _Combined(valid=False, relation=None)
    if any(o.relation is None for o in outcomes):
        return _Combined(valid=False, relation=None)
    first = outcomes[0].relation
    if any(o.relation != first for o in outcomes[1:]):
        return _Combined(valid=False, relation=None)  # disagreement between run1/run2
    return _Combined(valid=True, relation=first)


class LLMClient:
    """Wraps a `FallbackLLMClient` with the cache/retry/validation/
    injection-defense behaviour PLAN.md's B5 line item asks for. Retry and
    prompt-injection/Pydantic validation live one layer down
    (`fallback.py`'s `retries_per_provider`, `prompting.py`,
    `base.parse_model_answer`) — this class's own, distinct job is the
    cache and the domain-facing `assess_match` boundary described above.
    """

    def __init__(self, fallback: FallbackLLMClient) -> None:
        self._fallback = fallback
        self._cache: dict[str, LlmRunOutcome] = {}
        self._extraction_cache: dict[str, LlmExtractClaimsOutcome] = {}

    def _run_cached(self, request: LlmMatchRequest) -> LlmRunOutcome:
        key = _cache_key(request)
        if key in self._cache:
            return self._cache[key]
        outcome = self._fallback.run(request)
        self._cache[key] = outcome
        return outcome

    def _run_uncached(self, request: LlmMatchRequest) -> LlmRunOutcome:
        return self._fallback.run(request)

    def assess_match(
        self, request: LlmMatchRequest, *, deterministic_ceiling: Ceiling
    ) -> LlmResult:
        """Produce the `LlmResult` `decide_forward` will fold into its
        verdict. `deterministic_ceiling` must be the ceiling the pure gate
        logic already computed — see module docstring for why this is the
        entire "never raises" guarantee.
        """
        if deterministic_ceiling is Ceiling.DIRECT:
            outcomes = [self._run_uncached(request) for _ in range(2)]
        else:
            outcomes = [self._run_cached(request)]

        combined = _combine_runs(outcomes)
        if not combined.valid:
            return LlmResult(valid=False)
        return LlmResult(
            valid=True,
            relation=combined.relation,
            ceiling=deterministic_ceiling if combined.relation == "CONTRADICTS" else None,
        )

    def extract_claims(self, request: LlmExtractClaimsRequest) -> LlmExtractClaimsOutcome:
        """B29 Part B2: one cached call per distinct segment (keyed on the
        segment text itself — identical text, e.g. boilerplate repeated
        across sections, is only ever sent to the model once). Unlike
        `assess_match`, there is no Q2 double-run requirement here (this is
        a proposal the deterministic I2 quote-verification step downstream
        still independently checks, not a verdict) — one real call,
        fallback/retry handled entirely by `FallbackLLMClient.
        run_extraction` underneath.
        """
        key = _extraction_cache_key(request)
        if key in self._extraction_cache:
            return self._extraction_cache[key]
        outcome = self._fallback.run_extraction(request)
        self._extraction_cache[key] = outcome
        return outcome

    def clear_cache(self) -> None:
        self._cache.clear()
        self._extraction_cache.clear()


__all__ = ["LLMClient"]
