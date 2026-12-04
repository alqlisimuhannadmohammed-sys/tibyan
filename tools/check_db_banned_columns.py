#!/usr/bin/env python3
"""I6 CI gate: no column in ref/core/evid/ops may be named score/rating/grade/risk
(or any variant containing those words), on a REAL PostgreSQL instance — this
runs `information_schema.columns`, it does not grep migration source files
(the task explicitly asked for the actual scan to be run, not just planned).

Usage:
    python tools/check_db_banned_columns.py postgresql://user:pass@host:port/db

Exit code 0: clean. Exit code 1: at least one forbidden column name found
(printed one per line, schema.table.column).
"""

from __future__ import annotations

import re
import sys

import psycopg

BANNED_PATTERN = re.compile(r"score|rating|grade|risk", re.IGNORECASE)

# Explicit allow-list (CLAUDE.md: a column may be allow-listed only with a
# documented, reviewed reason — empty today; the only near-miss so far,
# core.claims.quote_match_ratio, was *renamed* specifically to avoid needing
# one, per doc/DECISIONS.md#D-ENG-B2-2).
ALLOWED: set[str] = set()

SCHEMAS = ("ref", "core", "evid", "ops")


def scan(dsn: str) -> list[str]:
    violations: list[str] = []
    with psycopg.connect(dsn) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT table_schema, table_name, column_name
            FROM information_schema.columns
            WHERE table_schema = ANY(%s)
            ORDER BY table_schema, table_name, column_name
            """,
            (list(SCHEMAS),),
        )
        for schema, table, column in cur.fetchall():
            qualified = f"{schema}.{table}.{column}"
            if qualified in ALLOWED:
                continue
            if BANNED_PATTERN.search(column):
                violations.append(qualified)
    return violations


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    violations = scan(argv[1])
    if violations:
        print("I6 VIOLATION — forbidden column name(s) found in a real PostgreSQL schema:")
        for v in violations:
            print(f"  {v}")
        return 1
    schemas = ", ".join(SCHEMAS)
    print(f"OK: no score|rating|grade|risk column in {schemas} (real information_schema scan).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
