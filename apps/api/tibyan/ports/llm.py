"""`LLMProvider` — the one abstract port any LLM adapter implements (B5).

Design mandate (CLAUDE.md, verbatim): "النموذج لا يرفع حكماً أبداً — فقط
القواعد الحتمية ترفع، والنموذج يفسّر أو يخفِّض" (the model never raises a
verdict — only deterministic rules raise; the model only interprets or
lowers). The taxonomy itself says the same thing about the type the gate
consumes (`packages/schemas/src/schema/taxonomy/verdict-ceiling.schema.json`):
"سقف القواعد الحتمية للحكم (**النموذج لا يرفع فوقه أبداً**)".

That contract is enforced *structurally* here, not just by convention:
`LlmRunOutcome` — the one type a provider adapter is able to construct — has
no field that can hold a `Ceiling`, a verdict string, or a legal citation.
A provider literally cannot express "upgrade to direct_contradiction"
because there is no field to put it in. See
`apps/api/tests/ports/test_llm_structural_contract.py` for the proof (field
introspection, not a behavioural test that could pass by accident).

The only place a `Ceiling`/`tibyan.domain.gates.LlmResult` value is ever
produced from provider output is `tibyan.adapters.llm.client.LLMClient.
assess_match`, which takes the already-computed deterministic ceiling as an
*input* and can only ever hand back that exact value or `None` — never a
higher one (see that module's docstring for the matching argument).

Layering: `ports` holds Protocols/dataclasses/exceptions only — no I/O, no
framework import, importable from `domain`-adjacent code without pulling in
`httpx`/`fastapi`/etc. (`apps/api/tibyan/ports/__init__.py` already commits
to this being "Protocol"-shaped, not a concrete ABC hierarchy).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from tibyan_schemas.enums import MatchRelation

# I17: closed dictionary only, read from the single generated source of
# truth (`packages/schemas`) — never hand-retyped here. `EXCEEDS` is part of
# the taxonomy but Analysis 5 §6.3.3 restricts the *registered model output*
# to that already-closed `Relation|None` type; nothing here narrows it
# further than the taxonomy itself does, so all five codes are accepted and
# it is `tibyan.domain.gates` (unchanged, B4) that only ever compares against
# "CONTRADICTS" — a provider claiming any other closed code simply never
# agrees with a contradiction gate, by the existing gate logic, not by a
# restriction added here.
ALLOWED_RELATIONS: frozenset[str] = frozenset(m.value for m in MatchRelation)


class LLMProviderError(RuntimeError):
    """Base class for every error an `LLMProvider.run()` call can raise.

    The fallback orchestrator (`tibyan.adapters.llm.fallback`) only ever
    catches subclasses of this — never a bare `Exception` — so a genuine
    programming bug (e.g. a `TypeError` in adapter code) propagates loudly
    instead of being silently swallowed and treated as "move to the next
    provider" (CLAUDE.md's "لا fallback صامت من عقدة sa" principle, applied
    here to providers instead of DB nodes).
    """


class LLMQuotaExceededError(LLMProviderError):
    """429 / insufficient_quota / billing-exhausted-style provider response.
    This is the ONLY error class that should trigger "move to the next
    provider in the fallback chain" per CLAUDE.md's fallback-order mandate
    ("عند نفاد الرصيد/عدم التوفر"). `LLMUnavailableError` (503/timeout/5xx)
    is the other.
    """


class LLMUnavailableError(LLMProviderError):
    """503 / timeout / connection-refused / other transient-outage response."""


class LLMAuthenticationError(LLMProviderError):
    """401/403 — a bad or revoked key. Not quota/availability, but still
    falls through the chain (CLAUDE.md: a dead key must not stall the whole
    audit); the owner-facing distinction is logged, never silently merged
    into "unavailable" (so a real outage is never confused with a
    misconfigured `.env`).
    """


class LLMResponseError(LLMProviderError):
    """The provider answered 2xx but the payload could not be parsed into a
    valid `LlmRunOutcome` (malformed JSON, relation outside the closed
    taxonomy, a field that looks like a legal citation — I3). Treated as a
    provider failure for fallback purposes: a provider that cannot produce a
    well-formed answer is exactly as useless as one that is down.
    """


class LLMAllProvidersFailedError(LLMProviderError):
    """Every provider in the configured chain failed. Raised explicitly —
    never a silent fallback to some 4th unconfigured behaviour. Carries the
    per-provider errors for diagnosis (never raw key/Authorization values —
    see `tibyan.adapters.llm.redaction`).
    """

    def __init__(self, attempts: tuple[ProviderAttempt, ...]) -> None:
        self.attempts = attempts
        names = ", ".join(f"{a.provider_name}: {type(a.error).__name__}" for a in attempts)
        super().__init__(f"all configured LLM providers failed in order: {names}")


@dataclass(frozen=True)
class ProviderAttempt:
    """One provider's outcome within a fallback chain run — for diagnosis
    and tests, never for logging raw secrets (I7-adjacent discipline applied
    to LLM keys, not just cookies/tokens).
    """

    provider_name: str
    error: BaseException


@dataclass(frozen=True)
class LlmMatchRequest:
    """Everything an `LLMProvider` needs to assess one claim/behavior match.
    Deliberately thin: no `legal_refs`, no free-text "what law applies" field
    — I3 forbids the model from ever inventing a legal citation, and the
    cheapest way to guarantee that a provider's answer can't smuggle one in
    through this *request* is to never ask it to reason about law at all.
    """

    claim_quote: str
    behavior_summary: str
    predicate_id: str | None
    allowed_relations: frozenset[str] = field(default_factory=lambda: ALLOWED_RELATIONS)
    language: str = "ar"


@dataclass(frozen=True)
class LlmRunOutcome:
    """One single raw model run (Analysis 5 §6.3.3's per-run shape, before
    the §6.13 Q2 run1/run2-minimum combination). NO field here can express a
    `Ceiling`/verdict/legal citation — that is the whole structural
    enforcement this port exists to provide. See module docstring.
    """

    relation: str | None
    note: str = ""

    def __post_init__(self) -> None:
        if self.relation is not None and self.relation not in ALLOWED_RELATIONS:
            raise LLMResponseError(
                f"relation {self.relation!r} is not in the closed MatchRelation "
                f"taxonomy (I17) — adapter must discard/reject, never pass through"
            )


@dataclass(frozen=True)
class LlmExtractClaimsRequest:
    """B29 Part B1 (E1): everything a provider needs to extract claims from
    ONE already-segmented chunk of policy text (`tibyan.domain.
    segmentation.segment_document`'s own `Segment`, never the whole
    document in one call — Analysis's own per-segment extraction design).
    `segment_text` is untrusted data from the audited site's own policy —
    `tibyan.adapters.llm.prompting`'s existing injection defense applies to
    it exactly as it already does to `LlmMatchRequest.claim_quote`.
    """

    segment_text: str
    language_hint: str = "ar"
    section_path: tuple[str, ...] = ()
    deadline: float | None = None
    """`time.monotonic()`-based wall-clock deadline for the WHOLE
    `extract_claims` stage this segment's call belongs to (not a per-call
    budget) -- `None` means "no stage deadline" (e.g. a test/lab call made
    outside `_run_extract_claims_e1`). Every real HTTP-backed provider caps
    its own request timeout (and, for `GroqProvider`, its retry/backoff
    sleeps) to whatever time is left until this deadline, so a single
    blocking call or a long `Retry-After` wait can no longer run past the
    stage's own `EXTRACTION_TIME_BUDGET_SECONDS` budget -- the real bug this
    field exists to close (a 90s budget that was only ever checked *between*
    `as_completed()` results, never during one still-in-flight call)."""


@dataclass(frozen=True)
class ExtractedClaimCandidate:
    """One model-proposed claim, already validated against the closed
    dictionaries (I17) by the adapter layer (`tibyan.adapters.llm.base.
    parse_extracted_claims`'s Pydantic model) before it ever reaches this
    plain dataclass — same "pydantic validates raw provider JSON, the port
    stays dependency-light" split `LlmRunOutcome`/`_RawAnswer` already use.

    Deliberately has NO `predicate_id`/`legal_refs` field (I3/B3: predicate
    assignment is a deterministic, non-model step —
    `tibyan.domain.predicate_assignment` — and no field here can ever hold
    a system/legal reference the model invented). `claim_type` is free text
    (not validated against a closed dictionary): no such dictionary exists
    in `packages/schemas` today (`doc/DECISIONS.md#D-ENG-B2-4`), so this
    field is only checked for non-blankness, same as `core.claims.claim_type`
    itself.
    """

    quote_text: str
    claim_type: str
    polarity: str
    modality: str
    condition_type: str
    actions: tuple[str, ...]
    data_categories: tuple[str, ...]


@dataclass(frozen=True)
class LlmExtractClaimsOutcome:
    """`candidates` already passed per-item Pydantic validation (closed
    dictionaries only, I17) — `rejected_count` is how many raw model-proposed
    items were discarded for failing that validation (an out-of-dictionary
    value, a blank quote, etc.), counted here so the stage can surface it in
    `core.audit_stages`/`evid.documents.detail` rather than silently
    vanishing. A rejected candidate never appears in `candidates` partially
    filled or coerced.
    """

    candidates: tuple[ExtractedClaimCandidate, ...]
    rejected_count: int = 0


@runtime_checkable
class LLMProvider(Protocol):
    """The single abstract method surface every LLM adapter implements.

    `name` identifies the provider for logging/fallback-chain diagnostics
    (never a key, never a header value — see `tibyan.adapters.llm.redaction`).
    """

    name: str

    def run(self, request: LlmMatchRequest) -> LlmRunOutcome:
        """Perform exactly one model call and return its raw outcome.

        Must raise one of the `LLMProviderError` subclasses above on any
        failure — never return a sentinel, never swallow an exception
        silently. Must never log/raise an exception message containing the
        raw API key or `Authorization` header value.
        """
        ...

    def extract_claims(self, request: LlmExtractClaimsRequest) -> LlmExtractClaimsOutcome:
        """B29 Part B1 (E1): propose claims found in one policy segment.

        Same failure contract as `run()` (raise an `LLMProviderError`
        subclass, never a sentinel) — a provider that cannot answer in the
        agreed shape at all (not just "found zero claims", a legitimate
        empty result) raises `LLMResponseError`, handled by the fallback
        chain exactly like a match-assessment failure.
        """
        ...


__all__ = [
    "ALLOWED_RELATIONS",
    "ExtractedClaimCandidate",
    "LLMAllProvidersFailedError",
    "LLMAuthenticationError",
    "LLMProvider",
    "LLMProviderError",
    "LLMQuotaExceededError",
    "LLMResponseError",
    "LLMUnavailableError",
    "LlmExtractClaimsOutcome",
    "LlmExtractClaimsRequest",
    "LlmMatchRequest",
    "LlmRunOutcome",
    "ProviderAttempt",
]
