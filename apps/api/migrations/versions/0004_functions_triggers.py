"""Append-only enforcement, hash chain, sealing, I2/I14 triggers

Revision ID: 0004_functions_triggers
Revises: 0003_evid
Create Date: 2026-11-18
"""

from __future__ import annotations

from migrations._sql import exec_sql_file

revision = "0004_functions_triggers"
down_revision = "0003_evid"
branch_labels = None
depends_on = None


def upgrade() -> None:
    exec_sql_file("0004_functions_triggers.sql")


def downgrade() -> None:
    raise NotImplementedError("see 0001_ref.py")
