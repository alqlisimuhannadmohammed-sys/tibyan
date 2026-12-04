"""`adapters.llm` — B5's real LLM provider adapter layer.

Modules:
  - `tibyan.ports.llm`        : the abstract `LLMProvider` port + closed
                                types (lives in `ports/`, not here, per the
                                `domain ← engines ← adapters/ports` layering
                                in CLAUDE.md).
  - `gemini.py` / `deepseek.py` / `grok.py` : the three real, network-backed
                                adapters.
  - `fake.py` / `replay.py`  : deterministic, network-free test doubles —
                                what nearly every automated test should use.
  - `base.py`                : shared HTTP-error classification + Pydantic
                                answer parsing (DRY across the three real
                                adapters).
  - `prompting.py`           : prompt construction + prompt-injection
                                defense + I3 legal-citation stripping.
  - `redaction.py`           : redaction-safe logging helpers (never log a
                                raw key/Authorization header value).
  - `config.py`              : `.env`-driven fallback-chain construction
                                (Gemini -> DeepSeek -> Grok by default,
                                dynamically swappable/extensible).
  - `fallback.py`            : `FallbackLLMClient`, the ordered-chain
                                orchestrator with explicit, non-silent
                                failure when every provider fails.
  - `client.py`              : `LLMClient`, the boundary that turns raw
                                provider output into
                                `tibyan.domain.gates.LlmResult` — the one
                                place a `Ceiling` is ever derived from model
                                activity, and the one place "never raises a
                                verdict" is a runtime guarantee, not just a
                                type-level one.
"""
