"""AI-06: `llm_probe` — the acceptance-test harness `doc/PLAN.md`'s B5 line
item names ("أداة `tools/llm_probe` (AI-06): 30-50 مثالاً عربياً/إنجليزياً
فعلياً، قياس صحة المخطط والاقتباسات والثبات") and Analysis 3 §1193 describes
identically: run each of `probe_examples.PROBE_EXAMPLES` against a real
provider TWICE and measure, per provider:

  - **schema validity** — did the provider answer with something that
    parses into a well-formed `LlmRunOutcome` at all (already enforced
    structurally by `tibyan.adapters.llm.base.parse_model_answer`/
    `LlmRunOutcome.__post_init__`'s closed-taxonomy check — this harness
    measures the *rate*, not the mechanism, which already exists).
  - **citation discipline (I3)** — does the model's `note` ever still
    contain something `strip_legal_citation_like` had to redact (defense in
    depth: should always be zero, since the redaction already runs inside
    `parse_model_answer` before this harness ever sees the outcome).
  - **stability** — do the two independent runs of the SAME example agree
    on `relation` (this is the same "two independent runs" discipline
    `tibyan.adapters.llm.client.LLMClient.assess_match` uses for a real
    DIRECT-pending gate call, reused here to MEASURE a provider rather than
    to combine one).

This module never calls a model by itself when imported (no network at
import time) — `tools/llm_probe.py` is the only thing that invokes
`run_probe` for real, and only when explicitly run by an operator (never
from the committed test suite or CI).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from tibyan.adapters.llm.probe_examples import ProbeExample
from tibyan.ports.llm import LlmMatchRequest, LLMProvider, LLMProviderError, LlmRunOutcome

# `strip_legal_citation_like`'s own redaction marker (tibyan.adapters.llm.
# prompting) — if this ever appears in a parsed outcome's `note`, the
# model volunteered something citation-like and the redaction had to act;
# this harness only ever COUNTS that happening, it never un-redacts it.
_CITATION_REDACTION_MARKER = "[redacted: possible legal citation"


@dataclass
class ProviderProbeResult:
    provider_name: str
    calls_attempted: int = 0
    schema_valid: int = 0
    stable_pairs: int = 0
    unstable_pairs: int = 0
    citation_like_leaked: int = 0
    provider_errors: dict[str, int] = field(default_factory=dict)

    def as_profile_dict(self) -> dict[str, Any]:
        total_pairs = self.stable_pairs + self.unstable_pairs
        return {
            "provider": self.provider_name,
            "calls_attempted": self.calls_attempted,
            "schema_valid_rate": _safe_rate(self.schema_valid, self.calls_attempted),
            "stability_rate": _safe_rate(self.stable_pairs, total_pairs),
            "citation_like_leaked": self.citation_like_leaked,
            "provider_errors": dict(sorted(self.provider_errors.items())),
        }


def _safe_rate(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


def probe_provider(
    provider: LLMProvider, examples: tuple[ProbeExample, ...]
) -> ProviderProbeResult:
    """Measures ONE provider's own real behaviour directly (never through
    `FallbackLLMClient` — that combines providers across a fallback chain,
    the opposite of what a per-provider acceptance profile needs). Never
    raises: every `LLMProviderError` is caught and tallied by exception
    class name (never the raw message body with any secret/header value —
    the exception classes themselves already enforce that, see
    `tibyan.ports.llm`), so one exhausted/unavailable provider never stops
    the probe from measuring the next one.
    """
    result = ProviderProbeResult(provider_name=provider.name)
    for example in examples:
        request = LlmMatchRequest(
            claim_quote=example.claim_quote,
            behavior_summary=example.behavior_summary,
            predicate_id=example.predicate_id,
            language=example.language,
        )
        outcomes: list[LlmRunOutcome | None] = []
        for _ in range(2):  # Q2's own "two independent runs" discipline, reused for measurement
            result.calls_attempted += 1
            try:
                outcome = provider.run(request)
            except LLMProviderError as exc:
                error_name = type(exc).__name__
                result.provider_errors[error_name] = result.provider_errors.get(error_name, 0) + 1
                outcomes.append(None)
                continue
            result.schema_valid += 1
            if _CITATION_REDACTION_MARKER in outcome.note:
                result.citation_like_leaked += 1
            outcomes.append(outcome)
        if outcomes[0] is not None and outcomes[1] is not None:
            if outcomes[0].relation == outcomes[1].relation:
                result.stable_pairs += 1
            else:
                result.unstable_pairs += 1
    return result


def run_probe(
    providers: list[LLMProvider], examples: tuple[ProbeExample, ...]
) -> dict[str, Any]:
    """The `provider_profile.json` shape itself — one entry per configured
    provider, in the same order `tibyan.adapters.llm.config.
    build_provider_chain` returns them.
    """
    return {
        "example_count": len(examples),
        "providers": [probe_provider(p, examples).as_profile_dict() for p in providers],
    }


__all__ = ["ProviderProbeResult", "probe_provider", "run_probe"]
