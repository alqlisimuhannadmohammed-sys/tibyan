"""Stub module proving the package builds, type-checks, and is importable.

Real shared primitives (Arabic normalization N1-N7, HMAC fingerprinting,
Shannon entropy, path redaction) land in B4/B7 per doc/PLAN.md. This module
is intentionally trivial — it exists only so B1's tooling (ruff, mypy
--strict, pytest, import-linter) has something real to run against.
"""

from __future__ import annotations


def placeholder_version() -> str:
    """Return a fixed marker string.

    Exists only to give B1's test/type/lint gates a real function to check.
    """
    return "tibyan-common/0.1.0-stub"
