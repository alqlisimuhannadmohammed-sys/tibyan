#!/usr/bin/env python3
"""SEC-05 runbook step: run one real retention-purge pass
(`tibyan.worker.retention.run_purge_expired_artifacts`) against a real
PostgreSQL. A real, auditable action invoked directly by a cron entry or an
operator — the same shape as `ops.purge_audit()`'s own SQL function (see
`tibyan.worker.retention`'s module docstring for why this is not wired into
a queue-polled `maintenance` worker instead).

Usage:
    python tools/run_retention_purge.py postgresql://tibyan_worker:...@host:port/db

Connect as `tibyan_worker` (0011_ops_grants_b23.sql grants it exactly the
SELECT on `ops.retention_policies` and INSERT on `evid.artifact_lifecycle`/
`ops.audit_log` this needs, nothing more).

Exits 0 whether or not anything was purged (zero purges is the correct,
documented outcome today — see the module docstring for why) and prints one
line per artifact actually purged, plus a final count.
"""

from __future__ import annotations

import sys

import psycopg

from tibyan.worker.retention import run_purge_expired_artifacts


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    dsn = argv[1]
    with psycopg.connect(dsn, autocommit=True) as conn:
        purged = run_purge_expired_artifacts(conn)
    for item in purged:
        print(
            f"body_deleted artifact_id={item['artifact_id']} "
            f"kind={item['policy_kind']} ttl_days={item['ttl_days']} "
            f"age_days={item['age_days']:.1f}"
        )
    print(f"OK: {len(purged)} artifact(s) purged this run.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
