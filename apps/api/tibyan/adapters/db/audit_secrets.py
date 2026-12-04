"""Real per-audit `fp_key` generation/lookup against `ops.audit_secrets`
(Stage 1 quick-fix #8, `doc/OPEN_QUESTIONS.md` B24's `#82`).

`ops.audit_secrets` itself has existed since B3 (`0002_core.sql`:
`CREATE TABLE ops.audit_secrets (audit_id uuid PRIMARY KEY REFERENCES
core.audits, fp_key bytea NOT NULL)`) with grants already in place
(`0006_roles_and_grants.sql`: `tibyan_worker` has INSERT/SELECT/UPDATE/
DELETE, `tibyan_api` is explicitly `REVOKE ALL`-ed) — but zero real writer
existed anywhere in the codebase before this module (confirmed by a direct
grep of `apps/api/tibyan` prior to writing this file). `/agent/v1/jobs/claim`
(`tibyan.agent_api.server`) served a static `"00" * 32` placeholder instead.

`evid.seal_evidence()` (`0004_functions_triggers.sql`, line "DELETE FROM
ops.audit_secrets WHERE audit_id = p_audit -- values can no longer be
guessed from fingerprints") already deletes the row on seal — verified by
direct reading of that SQL function before writing this module. This
module therefore never implements its own invalidation; it only ever
generates, stores, and looks the key back up.

I7: the raw key is never logged/printed anywhere in this module — only its
presence/absence and (at the one real call site that needs it) its hex
encoding for the wire are ever produced.
"""

from __future__ import annotations

import psycopg

from tibyan_common.fingerprint import generate_fp_key


def ensure_fp_key(conn: psycopg.Connection, audit_id: str) -> bytes:
    """Idempotently generates and stores a real, cryptographically random
    32-byte per-audit key, returning it. Safe to call more than once for the
    same audit (e.g. a retried stage application under `apply_stage_once`) —
    a key already stored is returned unchanged, never regenerated (silently
    rotating the key after sub-jobs were already enqueued with the first one
    would desync any scan node that already claimed a job for this audit).
    """
    row = conn.execute(
        "SELECT fp_key FROM ops.audit_secrets WHERE audit_id = %s", (audit_id,)
    ).fetchone()
    if row is not None:
        return bytes(row[0])
    fp_key = generate_fp_key()
    conn.execute(
        "INSERT INTO ops.audit_secrets (audit_id, fp_key) VALUES (%s, %s) "
        "ON CONFLICT (audit_id) DO NOTHING",
        (audit_id, fp_key),
    )
    row = conn.execute(
        "SELECT fp_key FROM ops.audit_secrets WHERE audit_id = %s", (audit_id,)
    ).fetchone()
    assert row is not None, f"ops.audit_secrets row missing right after insert for {audit_id}"
    return bytes(row[0])


def get_fp_key_hex(conn: psycopg.Connection, audit_id: str) -> str | None:
    """Real per-audit key lookup for `/agent/v1/jobs/claim` — hex-encoded
    (I7: the hex string is the only form ever serialized onto the wire, the
    raw `bytes` value never leaves this process). Returns `None` once
    `evid.seal_evidence()` has deleted the row, or if no key was ever
    generated for this audit (callers decide the fallback, if any).
    """
    row = conn.execute(
        "SELECT fp_key FROM ops.audit_secrets WHERE audit_id = %s", (audit_id,)
    ).fetchone()
    return bytes(row[0]).hex() if row is not None else None


__all__ = ["ensure_fp_key", "get_fp_key_hex"]
