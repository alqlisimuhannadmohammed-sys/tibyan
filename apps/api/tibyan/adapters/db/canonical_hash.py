"""Canonical encoding for evid.* row_hash (I9), per doc/spec/canonical-hash.md.

A subset of RFC 8785 (JSON Canonicalization Scheme): object keys sorted
lexicographically by UTF-16 code unit, no insignificant whitespace, UTF-8
output, and — narrower than RFC 8785 — integers only, no floating point
numbers (matching the project's own rule that fractional quantities such as
entropy are stored as scaled integers, e.g. entropy_millibits, specifically so
they hash deterministically; see Analysis 4 §4.5.1 "لا أعداد عشرية في ما
يُجزَّأ"). Each table gets a domain separator so the same field values under
two different tables never collide: ``"tibyan/v1/<table>\\n"``.

This module is intentionally dependency-free (stdlib only) so that both
apps/api (ingest service) and any future re-implementation (verify.py in the
audit bundle, which "does not import from the product" per Analysis 3 §4.5.9f)
can each implement it from the same written spec and cross-check against the
same test vectors in packages/schemas/testvectors/canonical-hash/.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any


class NonCanonicalValueError(ValueError):
    """Raised when a value cannot be represented in the canonical encoding."""


def _canon(value: Any) -> Any:
    if value is None or isinstance(value, bool | str):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        raise NonCanonicalValueError(
            f"float {value!r} is not allowed in the canonical encoding — "
            "scale to an integer before hashing (see entropy_millibits)"
        )
    if isinstance(value, Mapping):
        return {str(k): _canon(v) for k, v in value.items()}
    if isinstance(value, Sequence) and not isinstance(value, bytes | bytearray):
        return [_canon(v) for v in value]
    if isinstance(value, bytes | bytearray):
        return value.hex()
    raise NonCanonicalValueError(f"type {type(value)!r} is not allowed in the canonical encoding")


def canonical_json(fields: Mapping[str, Any]) -> bytes:
    """Serialize `fields` to the canonical byte form (sorted keys, no whitespace, UTF-8)."""
    canon = _canon(dict(fields))
    return json.dumps(canon, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )


def row_hash(table: str, fields: Mapping[str, Any]) -> bytes:
    """32-byte SHA-256 digest of a semantic row, per doc/spec/canonical-hash.md.

    `table` must be the fully-qualified ``schema.table`` name (e.g.
    ``"evid.events"``) and becomes the domain separator. `fields` must contain
    only the *semantic* columns (never a surrogate key such as ``event_id``;
    ``seq`` — the agent-assigned sequence number — is semantic and IS included).
    """
    separator = f"tibyan/v1/{table}\n".encode()
    return hashlib.sha256(separator + canonical_json(fields)).digest()
