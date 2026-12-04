"""evid schema: append-only observed evidence + hash chain tables

Revision ID: 0003_evid
Revises: 0002_core
Create Date: 2026-11-18
"""

from __future__ import annotations

from migrations._sql import exec_sql_file

revision = "0003_evid"
down_revision = "0002_core"
branch_labels = None
depends_on = None


def upgrade() -> None:
    exec_sql_file("0003_evid.sql")


def downgrade() -> None:
    raise NotImplementedError("see 0001_ref.py")
