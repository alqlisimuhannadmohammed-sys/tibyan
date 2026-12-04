"""Read access to `ref.predicate_specs` (seeded by B3's
`taxonomy_seed.py`) for the worker's `match` stage — the real source of
`required_level`/`states_rule`, never a value re-typed by hand in worker
code (DRY, I17: closed dictionaries only).
"""

from __future__ import annotations

import psycopg


def read_predicate_spec(
    conn: psycopg.Connection, predicate_id: str
) -> tuple[int | None, tuple[str, ...]]:
    row = conn.execute(
        "SELECT required_level, states_rule FROM ref.predicate_specs WHERE predicate_id = %s",
        (predicate_id,),
    ).fetchone()
    if row is None:
        return None, ()
    required_level, states_rule = row
    return required_level, tuple(states_rule or ())


__all__ = ["read_predicate_spec"]
