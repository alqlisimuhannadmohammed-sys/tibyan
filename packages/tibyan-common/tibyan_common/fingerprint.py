"""HMAC-SHA256 value fingerprinting — the I7 redaction-at-source primitive.

Analysis/Detailed Analysis 3.txt §4.4.2 ("التنقيح عند المصدر"): "البصمة =
HMAC-SHA256(fp_key, value) مقطوعة إلى 16 بايت" — exactly the shape
`evid.value_observations.value_fp bytea CHECK (octet_length(value_fp)=16)`
requires (`apps/api/migrations/sql/0003_evid.sql`).

This is a pure, dependency-free function: `tibyan_scanner` calls it with a
per-audit `fp_key` it receives over `/agent/v1` and never persists; nothing
here touches I/O, a database, or a clock. Named in CLAUDE.md as one of the
functions that must have exactly one implementation shared between
`apps/scanner` and `apps/api` ("مصدر واحد للحقيقة").
"""

from __future__ import annotations

import hmac
from hashlib import sha256

FP_KEY_LENGTH_BYTES = 32
FINGERPRINT_LENGTH_BYTES = 16


class InvalidFpKeyError(ValueError):
    """Raised when a fingerprint key is not exactly `FP_KEY_LENGTH_BYTES`."""


def fingerprint(fp_key: bytes, value: bytes) -> bytes:
    """16-byte HMAC-SHA256(fp_key, value), truncated per Analysis 3 §4.4.2.

    Truncating a MAC to 16 bytes still leaves 128 bits of forgery resistance
    (far beyond what matters here — comparison within one audit, not
    cryptographic non-repudiation), and matches the fixed-width DB column.
    """
    if len(fp_key) != FP_KEY_LENGTH_BYTES:
        raise InvalidFpKeyError(
            f"fp_key must be exactly {FP_KEY_LENGTH_BYTES} bytes, got {len(fp_key)}"
        )
    digest = hmac.new(fp_key, value, sha256).digest()
    return digest[:FINGERPRINT_LENGTH_BYTES]


def generate_fp_key(*, random_bytes: bytes | None = None) -> bytes:
    """A fresh, random per-audit fingerprint key.

    `random_bytes` exists only so tests can supply deterministic bytes
    without touching the module's randomness source; production callers must
    never pass it (the whole point of a per-audit key is that it is
    unpredictable — a fixed key would let fingerprints be correlated across
    audits, defeating the isolation Analysis 3 §4.4.2 requires).
    """
    if random_bytes is not None:
        if len(random_bytes) != FP_KEY_LENGTH_BYTES:
            raise InvalidFpKeyError(
                f"random_bytes must be exactly {FP_KEY_LENGTH_BYTES} bytes, "
                f"got {len(random_bytes)}"
            )
        return random_bytes
    import secrets

    return secrets.token_bytes(FP_KEY_LENGTH_BYTES)


__all__ = [
    "FINGERPRINT_LENGTH_BYTES",
    "FP_KEY_LENGTH_BYTES",
    "InvalidFpKeyError",
    "fingerprint",
    "generate_fp_key",
]
