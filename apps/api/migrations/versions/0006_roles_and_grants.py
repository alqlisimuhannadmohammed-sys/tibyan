"""Roles (tibyan_owner/api/worker/readonly) and GRANT/REVOKE statements

Revision ID: 0006_roles_and_grants
Revises: 0005_ops
Create Date: 2026-11-18
"""

from __future__ import annotations

from migrations._sql import exec_sql_file

revision = "0006_roles_and_grants"
down_revision = "0005_ops"
branch_labels = None
depends_on = None


def upgrade() -> None:
    exec_sql_file("0006_roles_and_grants.sql")


def downgrade() -> None:
    raise NotImplementedError("see 0001_ref.py")
