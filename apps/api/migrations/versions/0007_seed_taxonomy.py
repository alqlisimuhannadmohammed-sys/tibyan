"""Seed ref.taxonomy_terms/ref.entity_categories/ref.category_recipient_map/
ref.predicate_specs directly from packages/schemas/src/schema/taxonomy/*.json
(single source of truth — CLAUDE.md DRY principle, I17).

Revision ID: 0007_seed_taxonomy
Revises: 0006_roles_and_grants
Create Date: 2026-11-18
"""

from __future__ import annotations

from alembic import op

from tibyan.adapters.db.taxonomy_seed import seed_all

revision = "0007_seed_taxonomy"
down_revision = "0006_roles_and_grants"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    raw_conn = bind.connection.dbapi_connection
    counts = seed_all(raw_conn, commit=False)
    print(f"[0007_seed_taxonomy] seeded: {counts}")  # noqa: T201 — migration-time log, not app code


def downgrade() -> None:
    raise NotImplementedError("see 0001_ref.py")
