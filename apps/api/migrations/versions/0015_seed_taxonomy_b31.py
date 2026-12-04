"""B31 Part B (`doc/OPEN_QUESTIONS.md#4`, `doc/DECISIONS.md#D-OWNER-11`):
re-run the real taxonomy seed (`tibyan.adapters.db.taxonomy_seed.seed_all`)
now that `packages/schemas/src/schema/taxonomy/limitation-codes.schema.json`
carries two new, owner-approved codes (`consent_state_not_tested`,
`vantage_unverified`) under a bumped `NORMALIZED_VERSION` ("1.3").

`seed_all` always re-reads every taxonomy file fresh from disk and inserts
with `ON CONFLICT DO NOTHING` (idempotent, append-only per
`0004_functions_triggers.sql`) — this migration does not hand-list the two
new codes itself (I17/DRY: `packages/schemas` is the only source of truth),
it simply re-runs the exact same seed 0007 ran, which now naturally picks
up everything currently in those files under the new version.

Revision ID: 0015_seed_taxonomy_b31
Revises: 0014_legal_refs_pending_review
Create Date: 2026-11-28
"""

from __future__ import annotations

from alembic import op

from tibyan.adapters.db.taxonomy_seed import seed_all

revision = "0015_seed_taxonomy_b31"
down_revision = "0014_legal_refs_pending_review"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    raw_conn = bind.connection.dbapi_connection
    counts = seed_all(raw_conn, commit=False)
    print(f"[0015_seed_taxonomy_b31] seeded: {counts}")  # noqa: T201 — migration-time log


def downgrade() -> None:
    raise NotImplementedError("see 0001_ref.py")
