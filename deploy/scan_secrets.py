#!/usr/bin/env python3
"""DEPLOY-1 — key-leak scan for the exported tree / built image layers /
container logs.

`gitleaks` itself is not installed in this environment and was not
downloaded (this project's own security posture, plus this session's "no
downloading executables without the user confirming first" rule) — this
script is the documented substitute: the same default-gitleaks-style generic
high-entropy/API-key-shape regexes, applied to every text file under a
given root, skipping `.git/`. It reports path + line number + matched
pattern NAME only, never the matched substring itself (I7 — never print a
secret value, even a found one).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

PATTERNS: dict[str, re.Pattern[str]] = {
    "groq_key": re.compile(r"gsk_[A-Za-z0-9]{20,}"),
    "gemini_key": re.compile(r"AIza[0-9A-Za-z_\-]{30,}"),
    "openai_key": re.compile(r"sk-[A-Za-z0-9]{20,}"),
    "xai_key": re.compile(r"xai-[A-Za-z0-9]{20,}"),
    "deepseek_key": re.compile(r"\bsk-[a-f0-9]{32,}\b"),
    "hf_token": re.compile(r"hf_[A-Za-z0-9]{20,}"),
    "generic_aws_key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "private_key_block": re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "bearer_jwt_like": re.compile(r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"),
}

SKIP_DIR_NAMES = {".git", "node_modules", ".venv", "__pycache__", ".mypy_cache", ".ruff_cache"}
MAX_FILE_BYTES = 5_000_000


def iter_files(root: Path):
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        if any(part in SKIP_DIR_NAMES for part in p.parts):
            continue
        yield p


def scan(root: Path) -> int:
    hits = 0
    for path in iter_files(root):
        try:
            if path.stat().st_size > MAX_FILE_BYTES:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for name, pattern in PATTERNS.items():
            for m in pattern.finditer(text):
                line_no = text.count("\n", 0, m.start()) + 1
                print(f"[MATCH] {path}:{line_no} pattern={name}")
                hits += 1
    return hits


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: scan_secrets.py <root-dir>", file=sys.stderr)
        return 2
    root = Path(sys.argv[1])
    hits = scan(root)
    print(f"scan_secrets: {hits} potential match(es) under {root}")
    return 1 if hits else 0


if __name__ == "__main__":
    raise SystemExit(main())
