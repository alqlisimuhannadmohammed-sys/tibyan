"""The dynamic Gemini -> DeepSeek -> Grok fallback chain
(CLAUDE.md/tools.txt.txt's explicit requirement). `FallbackLLMClient` is
deliberately dumb: it holds an ordered list of `LLMProvider`s and tries them
in order, moving on only for the closed set of *expected* provider-failure
exceptions (`LLMProviderError` subclasses). Anything else (a real bug)
propagates immediately — "لا fallback صامت" (no silent fallback), applied to
providers the same way CLAUDE.md applies it to the `sa` DB node.

If every provider in the chain fails, `LLMAllProvidersFailedError` is raised
explicitly, carrying every attempt's provider name + exception type for
diagnosis — never a silent synthetic "neutral" answer invented here (that
distinction belongs to the caller: `tibyan.domain.gates._NEUTRAL_LLM` is a
documented domain-level default, not something this adapter manufactures).
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Sequence
from typing import TypeVar

from tibyan.adapters.llm.base import LLMDeadlineExceededError
from tibyan.ports.llm import (
    LLMAllProvidersFailedError,
    LlmExtractClaimsOutcome,
    LlmExtractClaimsRequest,
    LlmMatchRequest,
    LLMProvider,
    LLMProviderError,
    LlmRunOutcome,
    LLMUnavailableError,
    ProviderAttempt,
)

AttemptHook = Callable[[ProviderAttempt], None]
SuccessHook = Callable[[str], None]
_T = TypeVar("_T")

_logger = logging.getLogger(__name__)


class FallbackLLMClient:
    """`providers` is tried strictly in order. `retries_per_provider`
    (default 0) is only ever applied to `LLMUnavailableError` — a transient
    outage is worth one immediate retry before giving up on that provider;
    quota/auth/malformed-response failures are deterministic for the
    current request, so retrying them would only waste the fallback budget
    and the user's quota for no benefit.
    """

    # POLISH-3 item A: every call (one per claim, for extraction/matching)
    # used to retry a quota-exhausted provider from scratch, paying its full
    # connect/timeout cost again and again across a whole audit's worth of
    # claims. Skipping a provider for a short window after it has just
    # failed twice in a row keeps the fallback chain honest ("لا fallback
    # صامت" — the chain still fails loudly if every provider is down) while
    # not re-paying the same provider's timeout per claim. State is kept
    # per-process (this worker is long-running, single process) and is
    # intentionally NOT persisted — a restart resets it, which is correct:
    # a freshly-started worker has no evidence yet that a provider is bad.
    _BREAKER_FAILURE_THRESHOLD = 2
    _BREAKER_COOLDOWN_SECONDS = 600.0
    # VERDICT-POWER-5: a live incident showed the breaker opening on EVERY
    # provider within minutes, ending extraction at 0 claims. Root cause
    # traced to two real counting bugs, not a real outage:
    # (a) `LLMDeadlineExceededError` (this module's OWN synthetic "no stage
    #     time left" check -- never a real signal that the provider itself
    #     is bad) was counted as a provider failure exactly like a genuine
    #     429/5xx/connection error. A slow-but-working provider now never
    #     opens the breaker just because the stage ran out of time.
    # (b) several segments running concurrently (bounded concurrency) could
    #     each hit the same already-exhausted provider's 429 within the
    #     same instant, counting as 2+ separate failures and opening the
    #     breaker after one real outage event, not two. Failures within
    #     this short window collapse into one.
    _BREAKER_BURST_WINDOW_SECONDS = 2.0
    # Half-open probe: once a provider's cooldown has run for at least this
    # long, let ONE call through to test it again instead of continuing to
    # skip it outright for the rest of the full cooldown -- never end a
    # whole stage with 0 segments analysed just because every provider's
    # breaker opened at roughly the same time.
    _BREAKER_HALF_OPEN_AFTER_SECONDS = 30.0

    def __init__(
        self,
        providers: Sequence[LLMProvider],
        *,
        retries_per_provider: int = 0,
        on_attempt: AttemptHook | None = None,
        on_success: SuccessHook | None = None,
    ) -> None:
        if not providers:
            raise ValueError("FallbackLLMClient requires at least one provider")
        self.providers = tuple(providers)
        self.retries_per_provider = retries_per_provider
        self._on_attempt = on_attempt
        self._on_success = on_success
        self._consecutive_failures: dict[str, int] = {}
        self._skip_until: dict[str, float] = {}
        self._opened_at: dict[str, float] = {}
        self._last_failure_at: dict[str, float] = {}
        self._half_open_probe_in_flight: set[str] = set()

    def _provider_is_skipped(self, provider: LLMProvider) -> bool:
        until = self._skip_until.get(provider.name)
        if until is None or time.monotonic() >= until:
            return False
        # Half-open: once open long enough, let exactly one probe call
        # through instead of skipping outright for the whole cooldown.
        opened_at = self._opened_at.get(provider.name, 0.0)
        if (
            time.monotonic() - opened_at >= self._BREAKER_HALF_OPEN_AFTER_SECONDS
            and provider.name not in self._half_open_probe_in_flight
        ):
            self._half_open_probe_in_flight.add(provider.name)
            return False
        return True

    def _is_breaker_eligible(self, exc: LLMProviderError) -> bool:
        # (a) our own synthetic "stage time already up" check is never a
        # real signal that the PROVIDER is unhealthy -- a slow-but-working
        # provider must never open the breaker just because the stage ran
        # out of time around it.
        return not isinstance(exc, LLMDeadlineExceededError)

    def _record_failure(self, provider: LLMProvider, exc: LLMProviderError) -> None:
        self._half_open_probe_in_flight.discard(provider.name)
        if not self._is_breaker_eligible(exc):
            return
        now = time.monotonic()
        # (b) collapse a burst of near-simultaneous failures (e.g. several
        # concurrent segments all hitting the same exhausted provider's 429
        # within the same instant) into ONE failure event.
        last = self._last_failure_at.get(provider.name)
        if last is not None and now - last < self._BREAKER_BURST_WINDOW_SECONDS:
            self._last_failure_at[provider.name] = now
            return
        self._last_failure_at[provider.name] = now
        count = self._consecutive_failures.get(provider.name, 0) + 1
        self._consecutive_failures[provider.name] = count
        if count >= self._BREAKER_FAILURE_THRESHOLD:
            self._skip_until[provider.name] = now + self._BREAKER_COOLDOWN_SECONDS
            self._opened_at[provider.name] = now
            _logger.warning(
                "llm_provider_circuit_open provider=%s cooldown_s=%s",
                provider.name, self._BREAKER_COOLDOWN_SECONDS,
            )

    def _record_success(self, provider: LLMProvider) -> None:
        self._half_open_probe_in_flight.discard(provider.name)
        self._consecutive_failures.pop(provider.name, None)
        self._skip_until.pop(provider.name, None)
        self._opened_at.pop(provider.name, None)

    def run(self, request: LlmMatchRequest) -> LlmRunOutcome:
        return self._run_with_fallback(lambda provider: provider.run(request))

    def run_extraction(self, request: LlmExtractClaimsRequest) -> LlmExtractClaimsOutcome:
        """B29 Part B1/B2: the same provider-ordering/retry/fallback
        mechanics as `run()` above, for `extract_claims()` calls — one
        shared chain implementation, not a second one copy-pasted per
        request kind.
        """
        return self._run_with_fallback(lambda provider: provider.extract_claims(request))

    def _run_with_fallback(self, call: Callable[[LLMProvider], _T]) -> _T:
        attempts: list[ProviderAttempt] = []
        skipped_all = True
        for provider in self.providers:
            if self._provider_is_skipped(provider):
                continue
            skipped_all = False
            budget = self.retries_per_provider
            while True:
                try:
                    result = call(provider)
                    # logging.warning, not .info: no app-wide logging config
                    # exists (no basicConfig/handler anywhere in this repo),
                    # so .info would be silently swallowed -- the stdlib's
                    # "handler of last resort" only ever prints WARNING+ to
                    # stderr without one. This line is diagnostic, not a real
                    # warning condition.
                    _logger.warning("llm_provider_served provider=%s", provider.name)
                    self._record_success(provider)
                    if self._on_success is not None:
                        self._on_success(provider.name)
                    return result
                except LLMProviderError as exc:
                    attempt = ProviderAttempt(provider.name, exc)
                    attempts.append(attempt)
                    _logger.warning(
                        "llm_provider_attempt_failed provider=%s error=%s",
                        provider.name, type(exc).__name__,
                    )
                    if self._on_attempt is not None:
                        self._on_attempt(attempt)
                    if isinstance(exc, LLMUnavailableError) and budget > 0:
                        budget -= 1
                        continue
                    self._record_failure(provider, exc)
                    break
            # fall through to the next provider in the chain
        if skipped_all:
            # Every provider is still inside its cooldown AND none has
            # reached the half-open probe window yet -- never a silent
            # hang: probe the single LEAST-RECENTLY-FAILED provider (the one
            # most likely to have recovered) instead of trying every
            # provider for real at once, which would otherwise re-open every
            # breaker simultaneously again on a real, ongoing outage.
            probe = min(self.providers, key=lambda p: self._last_failure_at.get(p.name, 0.0))
            try:
                result = call(probe)
                _logger.warning("llm_provider_served provider=%s", probe.name)
                self._record_success(probe)
                if self._on_success is not None:
                    self._on_success(probe.name)
                return result
            except LLMProviderError as exc:
                attempt = ProviderAttempt(probe.name, exc)
                attempts.append(attempt)
                if self._on_attempt is not None:
                    self._on_attempt(attempt)
                self._record_failure(probe, exc)
        raise LLMAllProvidersFailedError(tuple(attempts))


__all__ = ["AttemptHook", "FallbackLLMClient"]
