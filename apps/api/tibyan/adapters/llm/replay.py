"""`ReplayLLMProvider` — replays canned provider responses recorded as JSON
fixture files, for integration-style tests that want to exercise the real
parsing path (`tibyan.adapters.llm.base.parse_model_answer`-equivalent
behaviour) without a network call. Distinct from `FakeLLMProvider`, which
hands back already-built `LlmRunOutcome`s directly — `ReplayLLMProvider`
replays the *raw provider-shaped* JSON a real HTTP response would have
carried, so fixture files double as regression evidence of what a real
provider once actually returned (captured manually, keys redacted before
ever being written to disk — see `doc/DECISIONS.md#D-ENG-B5-*`).

Fixture file shape (`list[dict]`, one dict per call, consumed in order):
    [
      {"raw_text": "{\"relation\": \"CONTRADICTS\", \"note\": \"...\"}"},
      {"error": "quota_exceeded", "message": "..."}
    ]
`"error"` is one of: "quota_exceeded", "unavailable", "authentication",
"response" — mapped to the matching `LLMProviderError` subclass.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tibyan.adapters.llm.base import parse_extracted_claims, parse_model_answer
from tibyan.ports.llm import (
    LLMAuthenticationError,
    LlmExtractClaimsOutcome,
    LlmExtractClaimsRequest,
    LlmMatchRequest,
    LLMProviderError,
    LLMQuotaExceededError,
    LLMResponseError,
    LlmRunOutcome,
    LLMUnavailableError,
)

_ERROR_MAP: dict[str, type[LLMProviderError]] = {
    "quota_exceeded": LLMQuotaExceededError,
    "unavailable": LLMUnavailableError,
    "authentication": LLMAuthenticationError,
    "response": LLMResponseError,
}


class ReplayLLMProvider:
    def __init__(
        self,
        name: str,
        fixture_path: str | Path | None = None,
        *,
        extraction_fixture_path: str | Path | None = None,
    ) -> None:
        self.name = name
        self.calls: list[LlmMatchRequest] = []
        self.extraction_calls: list[LlmExtractClaimsRequest] = []
        self._path = Path(fixture_path) if fixture_path is not None else None
        self._entries: list[dict[str, Any]] = (
            self._load(self._path) if self._path is not None else []
        )
        self._index = 0
        self._extraction_path = (
            Path(extraction_fixture_path) if extraction_fixture_path is not None else None
        )
        self._extraction_entries: list[dict[str, Any]] = (
            self._load(self._extraction_path) if self._extraction_path is not None else []
        )
        self._extraction_index = 0

    @staticmethod
    def _load(path: Path) -> list[dict[str, Any]]:
        entries = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(entries, list):
            raise ValueError(f"replay fixture {path} must contain a JSON list")
        return entries

    def run(self, request: LlmMatchRequest) -> LlmRunOutcome:
        self.calls.append(request)
        if self._path is None or self._index >= len(self._entries):
            raise IndexError(
                f"ReplayLLMProvider({self.name!r}) fixture {self._path} exhausted "
                f"after {self._index} calls — test bug, not a real adapter limitation"
            )
        entry = self._entries[self._index]
        self._index += 1
        if "error" in entry:
            error_cls = _ERROR_MAP.get(entry["error"])
            if error_cls is None:
                raise ValueError(f"unknown replay error kind {entry['error']!r}")
            raise error_cls(entry.get("message", f"replayed {entry['error']} from fixture"))
        return parse_model_answer(entry["raw_text"])

    def extract_claims(self, request: LlmExtractClaimsRequest) -> LlmExtractClaimsOutcome:
        self.extraction_calls.append(request)
        if self._extraction_path is None or self._extraction_index >= len(
            self._extraction_entries
        ):
            raise IndexError(
                f"ReplayLLMProvider({self.name!r}) extraction fixture "
                f"{self._extraction_path} exhausted after {self._extraction_index} calls — "
                "test bug, not a real adapter limitation"
            )
        entry = self._extraction_entries[self._extraction_index]
        self._extraction_index += 1
        if "error" in entry:
            error_cls = _ERROR_MAP.get(entry["error"])
            if error_cls is None:
                raise ValueError(f"unknown replay error kind {entry['error']!r}")
            raise error_cls(entry.get("message", f"replayed {entry['error']} from fixture"))
        return parse_extracted_claims(entry["raw_text"])


__all__ = ["ReplayLLMProvider"]
