"""`evid.lens_submissions` insert — the ONE evid.* write path `public_api`
performs directly (every other evid.* write goes through the worker's
ingest service only, per `0006_roles_and_grants.sql`'s own comment). This
module is deliberately the ONLY place that touches this table from Python:
`tibyan.public_api.routes_lens` calls it, `tibyan.domain.*` never imports it
(cannot — `.importlinter`'s `domain-is-pure` contract forbids `tibyan.domain`
from importing `tibyan.adapters` at all), and no `core.verdicts`/
`core.verdict_evidence` query anywhere in this codebase selects from this
table (see `apps/api/tests/db/test_lens_i11_isolation.py`, which greps the
whole `tibyan` source tree for `lens_submissions` to prove it).
"""

from __future__ import annotations

import uuid
from typing import Any

import psycopg
from psycopg.types.json import Json

from tibyan.adapters.db.canonical_hash import row_hash

TABLE = "evid.lens_submissions"


def insert_lens_submission(
    conn: psycopg.Connection,
    *,
    origin: str,
    policy_url: str | None,
    observed_domains: list[str],
    client_version: str,
    client_flags: dict[str, Any],
    consent_ack_version: str,
    install_token_fp: bytes,
) -> str:
    """Append one row and return its new `submission_id`. Append-only at the
    DB level too (`trg_no_mut_lens`) — there is no update function here.
    """
    submission_id = str(uuid.uuid4())
    semantic_fields = {
        "origin": origin,
        "policy_url": policy_url,
        "observed_domains": sorted(observed_domains),
        "client_version": client_version,
        "client_flags": client_flags,
        "consent_ack_version": consent_ack_version,
        "install_token_fp": install_token_fp,
    }
    digest = row_hash(TABLE, semantic_fields)
    conn.execute(
        """
        INSERT INTO evid.lens_submissions
          (submission_id, origin, policy_url, observed_domains, client_version,
           client_flags, consent_ack_version, install_token_fp, row_hash)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            submission_id,
            origin,
            policy_url,
            observed_domains,
            client_version,
            Json(client_flags),
            consent_ack_version,
            install_token_fp,
            digest,
        ),
    )
    return submission_id


__all__ = ["insert_lens_submission"]
