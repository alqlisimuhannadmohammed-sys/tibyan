"""ref schema: foundations and vocabularies

Revision ID: 0001_ref
Revises:
Create Date: 2026-11-18
"""

from __future__ import annotations

from migrations._sql import exec_sql_file

revision = "0001_ref"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    exec_sql_file("0001_ref.sql")


def downgrade() -> None:
    raise NotImplementedError(
        "B3 does not implement rollback for the initial schema — a fresh "
        "database is dropped and recreated in dev/test, per CLAUDE.md's "
        "append-only philosophy carried into schema evolution."
    )
