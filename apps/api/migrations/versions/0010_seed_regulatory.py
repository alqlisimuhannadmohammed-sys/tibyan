"""Seed ref.legal_topics/ref.topic_map (REG-01/REG-02, B16) from
tibyan.adapters.db.regulatory_seed — the project's own internal
regulatory-topic catalog, never a law name or article number (I3; see
that module's docstring for why `ref.legal_refs` itself stays at zero
rows this phase).

Revision ID: 0010_seed_regulatory
Revises: 0009_lens
Create Date: 2026-11-20
"""

from __future__ import annotations

from alembic import op

from tibyan.adapters.db.regulatory_seed import seed_regulatory_catalog

revision = "0010_seed_regulatory"
down_revision = "0009_lens"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    raw_conn = bind.connection.dbapi_connection
    counts = seed_regulatory_catalog(raw_conn, commit=False)
    print(f"[0010_seed_regulatory] seeded: {counts}")  # noqa: T201 — migration-time log, not app code


def downgrade() -> None:
    raise NotImplementedError("see 0001_ref.py")
