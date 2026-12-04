"""Redaction-at-source (I7) — Analysis/Detailed Analysis 3.txt §4.4.2:
"الكوكيز وقيم التخزين ومعاملات الاستعلام وحقول الجسم لا تغادر العقدة كقيم.
يغادر فقط الاسم، والبصمة، والطول، والإنتروبيا."

`RedactedValue` is the *only* representation of a captured secret this
package ever constructs — there is no function anywhere in `tibyan_scanner`
that returns a raw value alongside a fingerprint; the raw `bytes`/`str` is
consumed once, inside `redact_value`, and never stored on the returned
object (checked explicitly by `test_no_raw_value_leaves_scope` via `repr`/
`vars`/`__dict__` inspection, not just "the field doesn't exist" — see
`apps/scanner/tests/test_redaction.py`).
"""

from __future__ import annotations

from dataclasses import dataclass

from tibyan_common.charset import classify_charset
from tibyan_common.entropy import entropy_millibits
from tibyan_common.fingerprint import FP_KEY_LENGTH_BYTES, fingerprint, generate_fp_key


@dataclass(frozen=True)
class RedactedValue:
    """Exactly the four fields Analysis 3 §4.4.2 allows to leave the node:
    name, 16-byte fingerprint, length, entropy (millibits) — plus the
    closed charset class `evid.value_observations.charset_class` needs.
    No raw-value field exists on this type at all (structural I7).
    """

    name: str
    value_fp: bytes
    value_len: int
    entropy_millibits: int
    charset_class: str


class FpKeyDestroyedError(RuntimeError):
    """Raised by `FpKeyScope.redact` after `.destroy()` — a destroyed key
    must never be usable again, not even accidentally by a caller holding
    a stale reference."""


class FpKeyScope:
    """Holds one audit's `fp_key` in memory for exactly as long as that
    audit's redaction needs it, and nothing else. There is no method to
    read the key back out (no `.key` property, no `__repr__` that includes
    it) — the only operation this class exposes is "redact a value with
    it", matching Analysis 3 §4.4.2's "مفتاح fp_key خاص بكل مراجعة ... يُحذف
    من قاعدة البيانات عند ختم الأدلة": the scanner's own obligation is the
    mirror image — never persist it, never log it, drop it the moment the
    job is done.
    """

    def __init__(self, fp_key: bytes) -> None:
        if len(fp_key) != FP_KEY_LENGTH_BYTES:
            raise ValueError(f"fp_key must be {FP_KEY_LENGTH_BYTES} bytes, got {len(fp_key)}")
        self._fp_key: bytes | None = fp_key

    def __repr__(self) -> str:  # never let a raw key leak through a log/debugger
        return f"FpKeyScope(active={self._fp_key is not None})"

    @property
    def active(self) -> bool:
        return self._fp_key is not None

    def redact_value(self, name: str, raw: bytes) -> RedactedValue:
        if self._fp_key is None:
            raise FpKeyDestroyedError("fp_key already destroyed for this scope")
        return RedactedValue(
            name=name,
            value_fp=fingerprint(self._fp_key, raw),
            value_len=len(raw),
            entropy_millibits=entropy_millibits(raw),
            charset_class=classify_charset(raw),
        )

    def destroy(self) -> None:
        """Best-effort in-place zeroing (Python cannot guarantee a `bytes`
        object is scrubbed from memory, but we at minimum drop every
        reference this object held and make further use impossible)."""
        if self._fp_key is not None:
            self._fp_key = None

    def __enter__(self) -> FpKeyScope:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.destroy()


def new_fp_key_scope(*, random_bytes: bytes | None = None) -> FpKeyScope:
    """Generate a fresh per-audit key and wrap it in a scope. Production
    callers must never pass `random_bytes` (see `generate_fp_key`)."""
    return FpKeyScope(generate_fp_key(random_bytes=random_bytes))


__all__ = [
    "FpKeyDestroyedError",
    "FpKeyScope",
    "RedactedValue",
    "new_fp_key_scope",
]
