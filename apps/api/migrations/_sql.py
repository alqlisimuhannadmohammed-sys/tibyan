"""Shared helper so each versions/*.py file stays a one-line wrapper around
its hand-written SQL file in migrations/sql/ — the SQL is the reviewable
artifact, Alembic is only the ordering/bookkeeping layer (CLAUDE.md: no
autogenerate).
"""

from __future__ import annotations

from pathlib import Path

from alembic import op

_SQL_DIR = Path(__file__).resolve().parent / "sql"


def exec_sql_file(name: str) -> None:
    path = _SQL_DIR / name
    op.execute(path.read_text(encoding="utf-8"))
