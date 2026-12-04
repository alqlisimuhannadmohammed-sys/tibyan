"""CON-04/CON-06 (B22): `core.consent_matrix_cells`/
`core.consent_persistence_checks`, the two new derived-fact tables
`tibyan.worker.stages._compute_and_insert_consent_matrix` writes real rows
into from `tibyan.domain.consent_matrix` (pure).

Revision ID: 0012_consent_matrix
Revises: 0011_ops_grants_b23
Create Date: 2026-11-21
"""

from __future__ import annotations

from migrations._sql import exec_sql_file

revision = "0012_consent_matrix"
down_revision = "0011_ops_grants_b23"
branch_labels = None
depends_on = None


def upgrade() -> None:
    exec_sql_file("0012_consent_matrix.sql")


def downgrade() -> None:
    raise NotImplementedError("see 0001_ref.py")
