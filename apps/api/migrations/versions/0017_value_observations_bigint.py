"""B33 scanner-fix: widen `evid.value_observations.value_len`/
`entropy_millibits` from `int` (int4) to `bigint` (int8) -- a real captured
value above roughly 256 KB at max entropy overflows int4's range, which is
exactly the real `psycopg.errors.NumericValueOutOfRange` that crashed a
real `/jobs/{id}/complete` request mid-response (see
`.local-run/agent_api.log` and `migrations/sql/0017_value_observations_bigint.sql`
for the full evidence and reasoning).

Revision ID: 0017_value_observations_bigint
Revises: 0016_evid_observation_window
Create Date: 2026-11-29
"""

from __future__ import annotations

from migrations._sql import exec_sql_file

revision = "0017_value_observations_bigint"
down_revision = "0016_evid_observation_window"
branch_labels = None
depends_on = None


def upgrade() -> None:
    exec_sql_file("0017_value_observations_bigint.sql")


def downgrade() -> None:
    raise NotImplementedError("see 0001_ref.py")
