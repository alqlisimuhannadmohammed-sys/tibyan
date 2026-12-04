"""B9 public API support tables: ops.idempotency_keys, ops.api_tokens.

Revision ID: 0008_public_api
Revises: 0007_seed_taxonomy
Create Date: 2026-11-19
"""

from __future__ import annotations

from migrations._sql import exec_sql_file

revision = "0008_public_api"
down_revision = "0007_seed_taxonomy"
branch_labels = None
depends_on = None


def upgrade() -> None:
    exec_sql_file("0008_public_api.sql")


def downgrade() -> None:
    raise NotImplementedError("see 0001_ref.py")
