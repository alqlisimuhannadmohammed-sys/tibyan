#!/usr/bin/env python3
"""B28 — idempotent scan-node registration for a 100%-local run.

`python tools/register_scan_node.py <DATABASE_URL>` (or just `python
tools/register_scan_node.py` with `DATABASE_URL` already in the
environment, matching every other entry point in this prototype):

1. Loads this node's Ed25519 identity from `TIBYAN_NODE_KEY_FILE`
   (`tibyan_common.node_identity_file.ensure_node_identity_file`) —
   generating and saving a fresh one on first run, reusing it unchanged on
   every later run. The private key never leaves that file and is never
   printed/logged anywhere in this tool.
2. Registers (or re-registers, unchanged) the node's real public key in
   `ops.nodes` via the already-real, already-tested
   `tibyan.agent_api.nodes.register_node` — the same DB-backed function
   `apps/api/tests/db/test_lab_pipeline_e2e.py`/`test_b24_browser_capture_
   pipeline_e2e.py` already call in-process; this tool is the first place
   that calls it as its own standalone step rather than inline in a test.

**Idempotent in the strongest sense this project cares about:** re-running
this tool twice (same `TIBYAN_NODE_KEY_FILE`, same `TIBYAN_NODE_NAME`)
reuses the same on-disk private key (step 1) and `register_node`'s own
`ON CONFLICT (name) DO UPDATE` (step 2) updates the SAME `ops.nodes` row in
place rather than creating a second one — running `start-local.sh` many
times never accumulates duplicate scanner nodes.

**Vantage (`doc/ASSUMPTIONS.md`):** this tool always registers with
`pool='sa'` and `capabilities.vantage_verified=false` — an explicit, honest,
non-silent local-dev declaration that this node's real egress location was
never actually checked against the Saudi vantage pool it claims (no real
GeoIP service is reachable in this environment at all —
`tibyan_scanner.vantage`'s own module docstring, unchanged since B7). This
is NOT the "silent fallback from an `sa` node" CLAUDE.md bans: no fallback
ever happens here (`tibyan_scanner.vantage.verify_vantage` is simply never
invoked anywhere on the real capture path yet, a pre-existing, disclosed
B7/B19-B20 gap) — this flag only makes that pre-existing gap visible and
queryable instead of leaving it unstated.

I7: never prints/logs a private key, a raw cookie/fp_key, or any other
secret value — only the node's name, its real `node_id`, and its (public,
non-secret) `key_id`.
"""

from __future__ import annotations

import os
import sys

import psycopg

from tibyan.agent_api.nodes import register_node
from tibyan_common.node_identity_file import ensure_node_identity_file

DEFAULT_KEY_FILE = ".local-run/scanner-node.key"
DEFAULT_NODE_NAME = "scanner-local-dev"


def main(argv: list[str]) -> int:
    dsn = argv[1] if len(argv) > 1 else os.environ.get("DATABASE_URL")
    if not dsn:
        print(
            "الاستعمال: python tools/register_scan_node.py [DATABASE_URL]\n"
            "أو عيّن DATABASE_URL في البيئة أولاً (راجع LOCAL_RUN.md).",
            file=sys.stderr,
        )
        return 2

    key_file = os.environ.get("TIBYAN_NODE_KEY_FILE", DEFAULT_KEY_FILE)
    node_name = os.environ.get("TIBYAN_NODE_NAME", DEFAULT_NODE_NAME)
    lab_mode = os.environ.get("TIBYAN_LAB_MODE_ENABLED") == "1"

    identity = ensure_node_identity_file(key_file)

    with psycopg.connect(dsn, autocommit=True) as conn:
        node_id = register_node(
            conn,
            name=node_name,
            key_id=identity.key_id,
            public_key_bytes=identity.public_key_bytes,
            role="scanner",
            pool="sa",
            capabilities={
                # Honest, non-invented keys only — `ops.nodes.capabilities`'
                # own DDL comment already names exactly this shape
                # (`{lab_mode:false, chromium:"…", agent:"…"}`,
                # `apps/api/migrations/sql/0005_ops.sql`).
                "vantage_verified": False,
                "lab_mode": lab_mode,
                "local_dev": True,
            },
        )

    print(
        f"تم تسجيل العقدة: name={node_name!r} node_id={node_id} "
        f"key_id={identity.key_id} pool=sa (vantage_verified=false, ملف المفتاح: {key_file})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
