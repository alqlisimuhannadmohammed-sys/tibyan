"""Test/owner-only helper for the bearer-token placeholder scheme
(`doc/ASSUMPTIONS.md`, `doc/DECISIONS.md#D-ENG-B9-2`) — never exposed as an
HTTP route in this phase (no login/registration flow exists anywhere in the
analysis for R1; R3 adds real reviewer sessions, R4 adds real API keys).
Lets a test (or a human operator with direct database access) create a
`core.users` row and hand out a token for it, without ever persisting the
raw token anywhere.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid

import psycopg


def issue_api_token(
    conn: psycopg.Connection, *, login: str, role: str = "api_client"
) -> tuple[str, str]:
    """Creates `core.users` (if `login` is new) and one `ops.api_tokens`
    row. Returns `(user_id, raw_token)` — the raw token is returned exactly
    once and never stored; only its SHA-256 fingerprint is.
    """
    row = conn.execute("SELECT user_id FROM core.users WHERE login = %s", (login,)).fetchone()
    if row is None:
        user_id = str(uuid.uuid4())
        conn.execute(
            "INSERT INTO core.users (user_id, login, role) VALUES (%s, %s, %s)",
            (user_id, login, role),
        )
    else:
        user_id = str(row[0])
    token = secrets.token_urlsafe(32)
    fingerprint = hashlib.sha256(token.encode("utf-8")).digest()
    conn.execute(
        "INSERT INTO ops.api_tokens (token_fingerprint, user_id) VALUES (%s, %s)",
        (fingerprint, user_id),
    )
    return user_id, token


__all__ = ["issue_api_token"]
