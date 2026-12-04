"""`FakeLLMProvider` — a fully in-memory, programmable `LLMProvider` for
unit/integration tests. No network, no `.env`, deterministic. This is what
nearly every automated test in B5 (and later E6 callers) should use —
CLAUDE.md: committed automated tests must never hit real paid providers.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator

from tibyan.ports.llm import (
    ExtractedClaimCandidate,
    LlmExtractClaimsOutcome,
    LlmExtractClaimsRequest,
    LlmMatchRequest,
    LLMProviderError,
    LlmRunOutcome,
)


class FakeLLMProvider:
    """Returns canned outcomes/errors from a caller-supplied script.

    `script` is an iterable of either an `LlmRunOutcome` to return, or an
    `Exception` instance to raise — one entry consumed per `run()` call.
    Running past the end of a finite script is itself a test bug and raises
    `IndexError` loudly rather than looping silently.

    `extraction_script`/`extraction_fn` (B29 Part B1, optional): the same
    two shapes for `extract_claims()` calls, kept separate from
    `script`/`fn` so a test that only exercises match-assessment never has
    to supply extraction data it does not use. Calling `extract_claims()`
    without ever having configured either raises `NotImplementedError` —
    never a silently fabricated empty result.
    """

    def __init__(
        self,
        name: str,
        script: Iterator[LlmRunOutcome | Exception] | Callable[[LlmMatchRequest], LlmRunOutcome],
        *,
        extraction_script: (
            Iterator[LlmExtractClaimsOutcome | Exception]
            | Callable[[LlmExtractClaimsRequest], LlmExtractClaimsOutcome]
            | None
        ) = None,
    ) -> None:
        self.name = name
        self.calls: list[LlmMatchRequest] = []
        self.extraction_calls: list[LlmExtractClaimsRequest] = []
        if callable(script) and not isinstance(script, Iterator):
            self._fn: Callable[[LlmMatchRequest], LlmRunOutcome] | None = script
            self._script: Iterator[LlmRunOutcome | Exception] | None = None
        else:
            self._fn = None
            self._script = script
        self._extraction_fn: (
            Callable[[LlmExtractClaimsRequest], LlmExtractClaimsOutcome] | None
        ) = None
        self._extraction_script: Iterator[LlmExtractClaimsOutcome | Exception] | None = None
        if extraction_script is None:
            pass
        elif callable(extraction_script) and not isinstance(extraction_script, Iterator):
            self._extraction_fn = extraction_script
        else:
            self._extraction_script = extraction_script

    def run(self, request: LlmMatchRequest) -> LlmRunOutcome:
        self.calls.append(request)
        if self._fn is not None:
            return self._fn(request)
        assert self._script is not None
        try:
            outcome = next(self._script)
        except StopIteration as exc:
            raise IndexError(
                f"FakeLLMProvider({self.name!r}) script exhausted — test bug, "
                "not a real adapter limitation"
            ) from exc
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    def extract_claims(self, request: LlmExtractClaimsRequest) -> LlmExtractClaimsOutcome:
        self.extraction_calls.append(request)
        if self._extraction_fn is not None:
            return self._extraction_fn(request)
        if self._extraction_script is not None:
            try:
                outcome = next(self._extraction_script)
            except StopIteration as exc:
                raise IndexError(
                    f"FakeLLMProvider({self.name!r}) extraction_script exhausted — "
                    "test bug, not a real adapter limitation"
                ) from exc
            if isinstance(outcome, Exception):
                raise outcome
            return outcome
        raise NotImplementedError(
            f"FakeLLMProvider({self.name!r}) was never configured with extraction_script/"
            "extraction_fn — pass one if the test calls extract_claims()"
        )

    @classmethod
    def always_unavailable(cls, name: str = "fake") -> FakeLLMProvider:
        from tibyan.ports.llm import LLMUnavailableError

        def _fail(_: LlmMatchRequest) -> LlmRunOutcome:
            raise LLMUnavailableError("FakeLLMProvider.always_unavailable")

        def _fail_extraction(_: LlmExtractClaimsRequest) -> LlmExtractClaimsOutcome:
            raise LLMUnavailableError("FakeLLMProvider.always_unavailable")

        return cls(name, _fail, extraction_script=_fail_extraction)

    @classmethod
    def always_quota_exceeded(cls, name: str = "fake") -> FakeLLMProvider:
        from tibyan.ports.llm import LLMQuotaExceededError

        def _fail(_: LlmMatchRequest) -> LlmRunOutcome:
            raise LLMQuotaExceededError("FakeLLMProvider.always_quota_exceeded")

        def _fail_extraction(_: LlmExtractClaimsRequest) -> LlmExtractClaimsOutcome:
            raise LLMQuotaExceededError("FakeLLMProvider.always_quota_exceeded")

        return cls(name, _fail, extraction_script=_fail_extraction)

    @classmethod
    def always_returns(cls, relation: str | None, name: str = "fake") -> FakeLLMProvider:
        def _answer(_: LlmMatchRequest) -> LlmRunOutcome:
            return LlmRunOutcome(relation=relation, note="fake fixed answer")

        return cls(name, _answer)

    @classmethod
    def always_extracts(
        cls,
        candidates: tuple[ExtractedClaimCandidate, ...],
        name: str = "fake",
        *,
        rejected_count: int = 0,
    ) -> FakeLLMProvider:
        """Convenience constructor for extraction-only tests: a fixed
        `LlmExtractClaimsOutcome` for every `extract_claims()` call,
        `run()` left unconfigured (raises if a test calls it by mistake).
        """

        def _no_match(_: LlmMatchRequest) -> LlmRunOutcome:
            raise AssertionError(
                f"FakeLLMProvider({name!r}).always_extracts was not configured for run()"
            )

        def _answer(_: LlmExtractClaimsRequest) -> LlmExtractClaimsOutcome:
            return LlmExtractClaimsOutcome(
                candidates=tuple(candidates), rejected_count=rejected_count
            )

        return cls(name, _no_match, extraction_script=_answer)

    @classmethod
    def broken(cls, name: str = "fake") -> FakeLLMProvider:
        """Raises a non-`LLMProviderError` — simulates a real bug in the
        adapter, which must propagate loudly through the fallback chain
        rather than being treated as "move to the next provider" (never a
        silent fallback for an unclassified error).
        """

        def _bug(_: LlmMatchRequest) -> LlmRunOutcome:
            raise TypeError(
                "FakeLLMProvider.broken: simulated programming bug, not a provider failure"
            )

        return cls(name, _bug)


__all__ = ["FakeLLMProvider", "LLMProviderError"]
