"""`.env`-driven construction of the provider fallback chain
(CLAUDE.md: "التصميم يجب أن يسمح بتبديل أي مفتاح أو إضافة مزوّد جديد دون
تعديل المستدعين" — swapping any key, or adding a new provider, must need
zero caller changes).

The only two things that change to add a 4th provider are:
  1. a new adapter class implementing `LLMProvider` (anywhere — convention
     is `tibyan/adapters/llm/<name>.py`);
  2. one new line in `PROVIDER_REGISTRY` below, plus
     `AI_PROVIDER_FALLBACK_3=<name>` in `.env`.

No caller of `build_provider_chain()`/`FallbackLLMClient`/`LLMClient` is
ever touched — they only ever see the `LLMProvider` port.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping

from tibyan.adapters.llm.deepseek import DeepSeekProvider
from tibyan.adapters.llm.gemini import GeminiProvider
from tibyan.adapters.llm.grok import GROK_REQUEST_TIMEOUT_SECONDS, GrokProvider
from tibyan.adapters.llm.groq import GroqProvider
from tibyan.ports.llm import LLMProvider, LLMProviderError

ProviderFactory = Callable[[Mapping[str, str]], LLMProvider]


def _require(env: Mapping[str, str], key: str) -> str:
    value = env.get(key)
    if not value:
        raise LLMProviderError(
            f"{key} is not set — cannot build this provider. Set it in .env "
            "(never hardcode it, never commit it)."
        )
    return value


def _has(env: Mapping[str, str], key: str) -> bool:
    return bool(env.get(key))


def _build_gemini(env: Mapping[str, str]) -> LLMProvider:
    return GeminiProvider(
        api_key=_require(env, "GEMINI_API_KEY"),
        model=env.get("GEMINI_MODEL", "gemini-flash-latest"),
    )


def _build_deepseek(env: Mapping[str, str]) -> LLMProvider:
    return DeepSeekProvider(
        api_key=_require(env, "DEEPSEEK_API_KEY"),
        model=env.get("DEEPSEEK_MODEL", "deepseek-flash"),
    )


def _build_grok(env: Mapping[str, str]) -> LLMProvider:
    return GrokProvider(
        api_key=_require(env, "XAI_API_KEY"),
        model=env.get("GROK_MODEL_DEFAULT", "grok-4.5"),
        timeout=GROK_REQUEST_TIMEOUT_SECONDS,
    )


def _build_groq(env: Mapping[str, str]) -> LLMProvider:
    # Part G: Groq is a separate inference-hosting company from xAI/Grok --
    # its own key (`GROQ_API_KEY`, `gsk_...` shape), never `XAI_API_KEY`.
    return GroqProvider(
        api_key=_require(env, "GROQ_API_KEY"),
        model=env.get("GROQ_MODEL", "openai/gpt-oss-120b"),
    )


# Registered by the `.env` provider-name string used in
# AI_PROVIDER_PRIMARY/AI_PROVIDER_FALLBACK_1/_2/_3... — this dict is the
# *entire* extension point for a new provider (see module docstring).
PROVIDER_REGISTRY: dict[str, ProviderFactory] = {
    "gemini": _build_gemini,
    "deepseek": _build_deepseek,
    "grok": _build_grok,
    "groq": _build_groq,
}

# B31 Part C: the one `.env` key each registered provider's factory calls
# `_require` on — used by `build_provider_chain` to check "is this provider
# actually configured" WITHOUT constructing it (lazy/skip-on-missing-key),
# so adding a 4th provider needs one new line here too (same extension
# point as `PROVIDER_REGISTRY` above, never a second, separate mechanism).
PROVIDER_REQUIRED_KEY: dict[str, str] = {
    "gemini": "GEMINI_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
    "grok": "XAI_API_KEY",
    "groq": "GROQ_API_KEY",
}


def provider_chain_order(env: Mapping[str, str] | None = None) -> list[str]:
    """The configured provider *names* in order, read from
    `AI_PROVIDER_PRIMARY`, `AI_PROVIDER_FALLBACK_1`, `AI_PROVIDER_FALLBACK_2`,
    then `AI_PROVIDER_FALLBACK_3`, `_4`, ... for as long as they are set —
    so a 4th/5th provider needs no code change to this *function*, only a
    new `.env` line plus the registry entry above.
    """
    env = env if env is not None else os.environ
    order: list[str] = []
    primary = env.get("AI_PROVIDER_PRIMARY", "gemini")
    if primary:
        order.append(primary)
    fallback_1 = env.get("AI_PROVIDER_FALLBACK_1", "deepseek")
    if fallback_1:
        order.append(fallback_1)
    fallback_2 = env.get("AI_PROVIDER_FALLBACK_2", "grok")
    if fallback_2:
        order.append(fallback_2)
    i = 3
    while True:
        extra = env.get(f"AI_PROVIDER_FALLBACK_{i}")
        if not extra:
            break
        order.append(extra)
        i += 1
    return order


def build_provider_chain(env: Mapping[str, str] | None = None) -> list[LLMProvider]:
    """Build the real, ordered `LLMProvider` chain from `.env`/environment.

    B31 Part C (`doc/DECISIONS.md#D-ENG-B31-2`): construction is lazy and
    skip-on-missing-key — a configured provider NAME with no registry entry
    is still a loud, immediate `LLMProviderError` (a real typo/misconfig,
    never silently dropped), but a known provider whose own required key is
    simply not set in this environment is SKIPPED, not fatal: the fallback
    chain is built from whatever providers actually have a key configured,
    in the same declared order. Only when the resulting chain would be
    completely empty (not ONE configured provider is usable) does this
    raise — with a bilingual (Arabic/English) message, since an operator
    reading worker logs may read either — because a gate/extraction call
    with zero real providers is a real, loud misconfiguration, not a
    silent no-op.
    """
    env = env if env is not None else os.environ
    chain: list[LLMProvider] = []
    configured_names: list[str] = []
    for name in provider_chain_order(env):
        factory = PROVIDER_REGISTRY.get(name)
        if factory is None:
            raise LLMProviderError(
                f"unknown LLM provider {name!r} configured in AI_PROVIDER_* — "
                f"known providers: {sorted(PROVIDER_REGISTRY)}. Register a new "
                "adapter in PROVIDER_REGISTRY before referencing it in .env."
            )
        configured_names.append(name)
        required_key = PROVIDER_REQUIRED_KEY.get(name)
        if required_key is not None and not _has(env, required_key):
            continue  # skip-on-missing-key — not fatal, see docstring above
        chain.append(factory(env))
    if not chain:
        raise LLMProviderError(
            "لا يوجد أي مزوّد ذكاء اصطناعي صالح للاستخدام — كل المزوّدين المُعدّين "
            f"({sorted(set(configured_names))}) بلا مفتاح API مضبوط في البيئة. "
            "اضبط مفتاحاً واحداً على الأقل (مثال: GROQ_API_KEY) في .env/.env.local. "
            "No usable AI provider — every configured provider "
            f"({sorted(set(configured_names))}) is missing its required API key "
            "in the environment. Set at least one key (e.g. GROQ_API_KEY) in "
            ".env/.env.local."
        )
    return chain


__all__ = ["PROVIDER_REGISTRY", "build_provider_chain", "provider_chain_order"]
