"""Minimal real audit creation for a Lab Mode target — the one piece of
`tibyan.public_api` this phase actually needs (kick off + poll), factored
here so both the thin public_api server and tests can call the same real
DB-writing code. Production (`mode='live'`) audit creation belongs to B9's
full public API and is explicitly out of scope here.
"""

from __future__ import annotations

import uuid
from typing import Any

import psycopg
from psycopg.types.json import Json

from tibyan.worker.pipeline import start_audit

TAXONOMY_VERSION = "1.3"


def create_lab_audit(
    conn: psycopg.Connection,
    *,
    etld1: str,
    site_url: str,
    policy_url: str | None = None,
    policy_text: str | None = None,
    claim: dict[str, Any] | None = None,
) -> str:
    """Insert `core.targets`/`core.audits` for a `mode='lab'` audit and
    enqueue its entry-point stage. `claim` carries the already-known lab
    ground-truth `LabClaim` fields (quote_text/predicate_id/polarity/
    modality/condition_type/actions/data_categories) — real values from
    the lab scenario package's own module, copied in by the caller (this
    module itself never imports that package — see
    `.importlinter#production-never-imports-lab`).

    B29 Part A/A4: `policy_url`/`claim` are now optional (E1 path — real
    extraction, no fixture claim known in advance); `policy_text` (A3,
    user-supplied document) is new. **`"claim"` is only ever added to
    `scan_profile` when the caller actually passed one** — not even as a
    `None` value — because `tibyan.worker.stages.run_validate_target`
    distinguishes "no claim key at all" (E1 path, claim not required) from
    "a `claim` key present but malformed" (the old fixture-path failure
    mode, unchanged) by literal key presence (`"claim" in scan_profile`).
    """
    target_id = uuid.uuid4()
    conn.execute(
        "INSERT INTO core.targets (target_id, normalized_origin, etld1) VALUES (%s, %s, %s)",
        (target_id, site_url, etld1),
    )
    audit_id = uuid.uuid4()
    scan_profile: dict[str, Any] = {
        "profile_id": "sa_visitor_v1",
        "site_url": site_url,
        "policy_url": policy_url,
        "policy_text": policy_text,
    }
    if claim is not None:
        scan_profile["claim"] = claim
    conn.execute(
        """
        INSERT INTO core.audits
          (audit_id, target_id, source, mode, authorization_ack, scan_profile,
           taxonomy_version, ruleset_version, prompt_set_version)
        VALUES (%s, %s, 'ci_self_check', 'lab', %s, %s, %s, 'b8-thin-slice', 'b8-thin-slice')
        """,
        (
            audit_id,
            target_id,
            Json({"text_version": "test", "accepted_at": "now", "requester_hash": "b8-test"}),
            Json(scan_profile),
            TAXONOMY_VERSION,
        ),
    )
    start_audit(conn, str(audit_id))
    return str(audit_id)


__all__ = ["create_lab_audit"]
