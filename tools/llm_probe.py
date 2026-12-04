#!/usr/bin/env python3
"""AI-06 CLI: runs `tibyan.adapters.llm.probe`'s harness against the REAL
configured provider chain (`.env`) and writes `provider_profile.json`.

Never runs automatically from the committed test suite or CI — real
network calls, real (free-tier or paid) provider quota cost, same opt-in
discipline as `apps/api/tests/test_llm_live_smoke.py`'s `TIBYAN_RUN_LIVE_LLM`
gate. An operator runs this by hand, deliberately, when they want a fresh
`provider_profile.json`.

Usage:
    PYTHONUTF8=1 uv run python tools/llm_probe.py [output_path]

Never logs/prints a raw API key or full raw response body — only the
already-redacted, already-aggregated `provider_profile.json` shape
(`tibyan.adapters.llm.probe.run_probe`) is ever written or printed.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "apps" / "api"))

from tibyan.adapters.llm.config import build_provider_chain  # noqa: E402
from tibyan.adapters.llm.env_loading import load_dotenv_into_environ  # noqa: E402
from tibyan.adapters.llm.probe import run_probe  # noqa: E402
from tibyan.adapters.llm.probe_examples import PROBE_EXAMPLES  # noqa: E402
from tibyan.ports.llm import LLMProviderError  # noqa: E402


def main(argv: list[str]) -> int:
    load_dotenv_into_environ(REPO_ROOT / ".env")
    output_path = Path(argv[0]) if argv else REPO_ROOT / "provider_profile.json"

    try:
        providers = build_provider_chain()
    except LLMProviderError as exc:
        print(f"could not build any provider chain: {type(exc).__name__}: {exc}")
        return 1

    profile = run_probe(providers, PROBE_EXAMPLES)
    output_path.write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"wrote {output_path} "
        f"({len(providers)} provider(s), {len(PROBE_EXAMPLES)} examples each)"
    )
    for entry in profile["providers"]:
        print(
            f"  {entry['provider']}: schema_valid_rate={entry['schema_valid_rate']} "
            f"stability_rate={entry['stability_rate']} "
            f"errors={entry['provider_errors']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
