"""OPS-04/SEC-05 (B23): GRANT INSERT on ops.audit_log to tibyan_api/
tibyan_worker, and GRANT SELECT on ops.retention_policies to
tibyan_worker — neither existed when those tables were built in B3
because no writer existed yet.

Revision ID: 0011_ops_grants_b23
Revises: 0010_seed_regulatory
Create Date: 2026-11-20
"""

from __future__ import annotations

from migrations._sql import exec_sql_file

revision = "0011_ops_grants_b23"
down_revision = "0010_seed_regulatory"
branch_labels = None
depends_on = None


def upgrade() -> None:
    exec_sql_file("0011_ops_grants_b23.sql")


def downgrade() -> None:
    raise NotImplementedError("see 0001_ref.py")
