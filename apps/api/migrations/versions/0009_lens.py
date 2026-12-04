"""B11 (عدسة تبيان): evid.lens_submissions — structurally isolated (I11).

Revision ID: 0009_lens
Revises: 0008_public_api
Create Date: 2026-11-20
"""

from __future__ import annotations

from migrations._sql import exec_sql_file

revision = "0009_lens"
down_revision = "0008_public_api"
branch_labels = None
depends_on = None


def upgrade() -> None:
    exec_sql_file("0009_lens.sql")


def downgrade() -> None:
    raise NotImplementedError("see 0001_ref.py")
