"""B16 follow-up (this session): `ref.legal_refs.pending_owner_review`
(boolean, NOT NULL, default true) — a second verification state alongside
the existing `verified_by`/`verified_at NOT NULL` guarantee, for the new
AI-assisted-fetch seeding path. See `migrations/sql/0014_legal_refs_pending_
review.sql` for the full rationale and `doc/DECISIONS.md#D-ENG-B16-5`.

Revision ID: 0014_legal_refs_pending_review
Revises: 0013_seed_entities
Create Date: 2026-11-21
"""

from __future__ import annotations

from migrations._sql import exec_sql_file

revision = "0014_legal_refs_pending_review"
down_revision = "0013_seed_entities"
branch_labels = None
depends_on = None


def upgrade() -> None:
    exec_sql_file("0014_legal_refs_pending_review.sql")


def downgrade() -> None:
    raise NotImplementedError("see 0001_ref.py")
