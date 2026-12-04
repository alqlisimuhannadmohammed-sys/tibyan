"""B33c item 4 (I14): `evid.sessions.observation_window_ms`/
`observation_window_capped` -- the real `sa_visitor_v1` observation-window
outcome each captured session actually measured. See
`migrations/sql/0016_evid_observation_window.sql` and
`doc/phases/B33c-report.md`.

Revision ID: 0016_evid_observation_window
Revises: 0015_seed_taxonomy_b31
Create Date: 2026-11-29
"""

from __future__ import annotations

from migrations._sql import exec_sql_file

revision = "0016_evid_observation_window"
down_revision = "0015_seed_taxonomy_b31"
branch_labels = None
depends_on = None


def upgrade() -> None:
    exec_sql_file("0016_evid_observation_window.sql")


def downgrade() -> None:
    raise NotImplementedError("see 0001_ref.py")
