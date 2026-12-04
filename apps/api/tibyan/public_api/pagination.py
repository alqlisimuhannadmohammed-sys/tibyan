"""Cursor-based pagination (Analysis 3 §4.7.1: "ترقيم بمؤشر (cursor)") for
every `GET .../claims`/`.../verdicts`/`GET /audits` list endpoint. A real
keyset cursor, not an offset — `WHERE (sort_key) > (cursor)` — so a row
inserted after the first page is fetched never shifts a later page's
results, and the cursor is opaque base64 to the client (it may change shape
without breaking anyone depending on it being a plain integer).
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from typing import Any

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


def encode_cursor(parts: tuple[Any, ...]) -> str:
    raw = json.dumps(list(parts), default=str, ensure_ascii=False, separators=(",", ":"))
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii")


def decode_cursor(cursor: str) -> tuple[Any, ...]:
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
        parts = json.loads(raw)
        if not isinstance(parts, list):
            raise ValueError("cursor payload is not a list")
        return tuple(parts)
    except Exception as exc:  # noqa: BLE001 - any decode failure is one "bad cursor" case
        raise ValueError(f"invalid cursor: {cursor!r}") from exc


@dataclass(frozen=True)
class Page:
    items: list[dict[str, Any]]
    next_cursor: str | None


def clamp_limit(limit: int | None) -> int:
    if limit is None:
        return DEFAULT_PAGE_SIZE
    return max(1, min(limit, MAX_PAGE_SIZE))


__all__ = [
    "DEFAULT_PAGE_SIZE",
    "MAX_PAGE_SIZE",
    "Page",
    "clamp_limit",
    "decode_cursor",
    "encode_cursor",
]
