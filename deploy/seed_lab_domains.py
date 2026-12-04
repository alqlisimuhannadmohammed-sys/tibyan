#!/usr/bin/env python3
"""DEPLOY-1 — seed `core.authorized_domains` with ONLY the `*.lab` fixture
hosts this deployment's own `deploy/lab_site_server.py` serves.

Deliberately reuses the existing operator tool (`tools/authorize_domain.py`
-> its real `psycopg` + `write_audit_log` path), never a second/parallel
way to write this table (I9/OPS-04, and the DRY discipline every tool in
`tools/` already documents). This script only loops that same tool over
every scenario's main host, `--update` so re-running on every container
restart is a no-op after the first run, matching `tools/
register_scan_node.py`'s own idempotency precedent.

**Security note (B30 §1, unchanged):** this never authorizes a real
third-party domain — only synthetic `*.lab` hosts this exact container
serves itself. There is still no public HTTP endpoint for this; it is only
ever run as a one-shot startup step with direct DB access, same as the
operator tool it wraps.
"""

from __future__ import annotations

import subprocess
import sys

from tibyan_lab.scenarios.registry import ALL_SCENARIOS


def main() -> int:
    hosts = sorted({f"{s.scenario_id}.lab" for s in ALL_SCENARIOS})
    failures = 0
    for host in hosts:
        result = subprocess.run(
            [
                sys.executable,
                "tools/authorize_domain.py",
                "--domain",
                host,
                "--basis",
                "deploy-1_lab_fixture: served by this container's own deploy/lab_site_server.py",
                "--authorized-by",
                "operator:deploy-1-startup",
                "--no-expiry",
                "--update",
            ],
            check=False,
        )
        if result.returncode != 0:
            failures += 1
            print(f"seed_lab_domains: FAILED for {host}", file=sys.stderr)
    if failures:
        print(f"seed_lab_domains: {failures}/{len(hosts)} failed", file=sys.stderr)
        return 1
    print(f"seed_lab_domains: authorized {len(hosts)} *.lab fixture hosts", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
