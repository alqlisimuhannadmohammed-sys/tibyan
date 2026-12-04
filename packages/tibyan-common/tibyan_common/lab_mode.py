"""Single source of truth for the Lab Mode flag and `*.lab` host allow-list.

**Moved here in B7 from `lab/tibyan_lab/capability.py` (where B6 first built
it) — see `doc/DECISIONS.md#D-ENG-B7-1`.** B6's module is kept and now
re-exports everything from here unchanged (same names, same behaviour, same
tests still pass) so no B6 caller needed to change. The move was forced by
two CLAUDE.md rules landing on the same fact at once:

1. `apps/scanner` needs this exact logic for real this time: Analysis 3
   §4.4.4's egress-guard has "استثناء صريح واحد فقط: نطاقات `*.lab` ...
   ضمن Lab Mode" as the *only* carve-out in the whole SSRF defense, and the
   task that commissioned B7 says explicitly to respect/check B6's flag,
   "not duplicate it".
2. The `.importlinter` contract `production-never-imports-lab` (B6) forbids
   `tibyan_scanner` from importing `tibyan_lab` at all — so "import it from
   `tibyan_lab`" and "don't duplicate it" cannot both be satisfied unless
   the canonical copy lives one layer lower, in `tibyan_common`, which both
   `tibyan_scanner` and `tibyan_lab` are free to import. That is exactly
   the shape CLAUDE.md already prescribes for cross-package primitives
   ("الدوال المشتركة بين الماسح وAPI ... في packages/tibyan-common حصراً").

Nothing about the *behaviour* changed: same env var name, same truthy set,
same `*.lab`-only host rule, same fail-closed default.
"""

from __future__ import annotations

import os

LAB_MODE_ENV_VAR = "TIBYAN_LAB_MODE_ENABLED"

# Values that enable the mode explicitly — anything else (absence, empty,
# "0", "false", a typo) stays disabled. No implicit leniency (fail closed).
_TRUTHY = frozenset({"1", "true", "yes", "on"})

_LAB_TLD_SUFFIX = ".lab"
_LAB_BARE_HOST = "lab"


class LabModeDisabledError(RuntimeError):
    """Raised when a caller attempts a lab-mode path without
    `TIBYAN_LAB_MODE_ENABLED` explicitly set in the runtime environment —
    no silent fallback (CLAUDE.md)."""


class NotALabHostError(RuntimeError):
    """Raised for any host outside the `*.lab` allow-list — even with Lab
    Mode enabled, a lab-mode code path may never touch a real production
    host (SEC-01/LAB-03)."""


def lab_mode_enabled(*, env: dict[str, str] | None = None) -> bool:
    """`True` only if `TIBYAN_LAB_MODE_ENABLED` is explicitly set to one of
    `_TRUTHY` (case-insensitive). Every other state — missing, empty,
    `"0"`, `"false"`, anything else — is `False`.
    """
    source = env if env is not None else os.environ
    raw = source.get(LAB_MODE_ENV_VAR, "")
    return raw.strip().lower() in _TRUTHY


def is_lab_host(host: str) -> bool:
    """`True` only for a `*.lab` host (or bare `lab`) — never a real
    domain, regardless of Lab Mode's own state."""
    normalized = host.strip().lower().rstrip(".")
    if not normalized:
        return False
    return normalized == _LAB_BARE_HOST or normalized.endswith(_LAB_TLD_SUFFIX)


def require_lab_mode(*, env: dict[str, str] | None = None) -> None:
    """Raise `LabModeDisabledError` unless the flag is actually enabled."""
    if not lab_mode_enabled(env=env):
        raise LabModeDisabledError(
            f"{LAB_MODE_ENV_VAR} غير مفعَّل — مسارات المختبر محظورة افتراضياً "
            "(doc/PLAN.md#B6, Analysis/Detailed Analysis 3.txt §وضع المختبر)."
        )


def require_lab_target(host: str, *, env: dict[str, str] | None = None) -> None:
    """The double guard any future capture path needs before touching a
    `*.lab` host: the flag *and* the host itself must both check out —
    enabling the flag never, by itself, excuses touching a non-lab host."""
    require_lab_mode(env=env)
    if not is_lab_host(host):
        raise NotALabHostError(
            f"{host!r} ليس مضيف *.lab — Lab Mode لا يسمح بلمس أي نطاق آخر (LAB-03/SEC-01)."
        )


__all__ = [
    "LAB_MODE_ENV_VAR",
    "LabModeDisabledError",
    "NotALabHostError",
    "is_lab_host",
    "lab_mode_enabled",
    "require_lab_mode",
    "require_lab_target",
]
