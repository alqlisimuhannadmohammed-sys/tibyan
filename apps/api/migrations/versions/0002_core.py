"""core schema: derived state, verdicts with C1-C12 applied directly

Revision ID: 0002_core
Revises: 0001_ref
Create Date: 2026-11-18
"""

from __future__ import annotations

from migrations._sql import exec_sql_file

revision = "0002_core"
down_revision = "0001_ref"
branch_labels = None
depends_on = None


def upgrade() -> None:
    exec_sql_file("0002_core.sql")


def downgrade() -> None:
    raise NotImplementedError("see 0001_ref.py")
