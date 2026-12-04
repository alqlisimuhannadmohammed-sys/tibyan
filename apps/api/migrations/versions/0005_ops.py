"""ops schema: queue, progress, LLM call log/cache, audit/purge log

Revision ID: 0005_ops
Revises: 0004_functions_triggers
Create Date: 2026-11-18
"""

from __future__ import annotations

from migrations._sql import exec_sql_file

revision = "0005_ops"
down_revision = "0004_functions_triggers"
branch_labels = None
depends_on = None


def upgrade() -> None:
    exec_sql_file("0005_ops.sql")


def downgrade() -> None:
    raise NotImplementedError("see 0001_ref.py")
