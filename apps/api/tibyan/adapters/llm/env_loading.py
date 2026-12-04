"""A deliberately tiny `.env` loader — used ONLY by the opt-in live smoke
test (`tests/adapters/llm/test_live_smoke.py`) to populate `os.environ`
from the project's real, gitignored `.env` file. Never imported by any
committed-automated-test path, never prints/logs a value it reads (it only
ever assigns into `os.environ`), and never overwrites a variable the
process environment already set (so an explicit `export FOO=bar` always
wins over the file).

Intentionally not a general-purpose dotenv implementation — no
interpolation, no multiline values, no export-keyword handling. If `.env`
ever needs more than `KEY=value` lines this should be replaced with a real
dependency (`python-dotenv`), not extended ad hoc.
"""

from __future__ import annotations

import os
from pathlib import Path


def load_dotenv_into_environ(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


__all__ = ["load_dotenv_into_environ"]
