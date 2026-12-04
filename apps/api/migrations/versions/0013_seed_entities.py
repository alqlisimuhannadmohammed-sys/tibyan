"""Seed ref.entities/ref.entity_domains/ref.entity_sources (ENT-02, B21)
from tibyan.adapters.db.entity_seed — the real, previously-fetched
Disconnect/Tracker Radar archives in references/repos/ (doc/licenses.md,
doc/DECISIONS.md#D-OWNER-1). No new table: all three targets already exist
since 0002_core.sql (B3); this migration only inserts rows, like
0010_seed_regulatory.

Revision ID: 0013_seed_entities
Revises: 0012_consent_matrix
Create Date: 2026-11-21
"""

from __future__ import annotations

from alembic import op

from tibyan.adapters.db.entity_seed import seed_entity_registry

revision = "0013_seed_entities"
down_revision = "0012_consent_matrix"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    raw_conn = bind.connection.dbapi_connection
    counts = seed_entity_registry(raw_conn, commit=False)
    print(f"[0013_seed_entities] seeded: {counts}")  # noqa: T201 — migration-time log, not app code


def downgrade() -> None:
    raise NotImplementedError("see 0001_ref.py")
