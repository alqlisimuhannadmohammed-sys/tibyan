"""LAW-INTEGRATION (Phase 1): seeds new `ref.legal_topics`/`ref.topic_map`
rows and the project's first-ever `ref.legal_refs` rows, extracted from
three official PDFs the owner uploaded directly this session
(`doc/legal/sources/`, SHA-256-logged). Every new `legal_refs` row keeps
migration `0014`'s own `pending_owner_review` default (`TRUE`) — none of
it reaches `tibyan.domain.regulatory.resolve_regulatory_relevance`/`rows_
to_persist` until the owner reviews `doc/legal/REVIEW-SHEET.md` and runs
`tools/approve_legal_refs.py`. See `tibyan.adapters.db.regulatory_seed`'s
own docstring and `doc/DECISIONS.md#D-ENG-B-LAW-INTEGRATION-1`.

Revision ID: 0018_seed_legal_refs
Revises: 0017_value_observations_bigint
Create Date: 2026-12-01
"""

from __future__ import annotations

from alembic import op

from tibyan.adapters.db.regulatory_seed import seed_regulatory_catalog

revision = "0018_seed_legal_refs"  # VERDICT-POWER-3 item 0: alembic_version
# is varchar(32); the original id here ("0018_seed_legal_refs_law_
# integration", 37 chars) overflowed it and crashed a fresh bootstrap with
# StringDataRightTruncation. Shortened; nothing downstream referenced the
# old id (this is still head) so no down_revision chain is broken.
down_revision = "0017_value_observations_bigint"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    raw_conn = bind.connection.dbapi_connection
    counts = seed_regulatory_catalog(raw_conn, commit=False)
    print(f"[0018_seed_legal_refs_law_integration] seeded: {counts}")  # noqa: T201


def downgrade() -> None:
    raise NotImplementedError("see 0001_ref.py")
