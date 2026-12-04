"""`ops.nodes` registration/lookup — the real (DB-backed) counterpart to
B7's in-memory `ServerState.node_public_keys` test double
(`apps/scanner/tests/_agent_v1_test_server.py`). A scan node's Ed25519
public key is registered here once (out-of-band, by an operator/test
fixture — never over the wire, matching Analysis 3 §4.4.7: "المفتاح العام
في ops.nodes") and every `/agent/v1` request is then verified against
*this* row, not a process-local dict, so the real `agent_api` server
behaves the same whether it is the same process that registered the node
or a separately-started one reading the same database.
"""

from __future__ import annotations

import uuid

import psycopg
from psycopg.types.json import Json


def register_node(
    conn: psycopg.Connection,
    *,
    name: str,
    key_id: str,
    public_key_bytes: bytes,
    role: str = "scanner",
    pool: str = "sa",
    capabilities: dict[str, object] | None = None,
) -> uuid.UUID:
    row = conn.execute(
        """
        INSERT INTO ops.nodes (name, role, pool, status, public_key, key_id, capabilities)
        VALUES (%s, %s, %s, 'active', %s, %s, %s)
        ON CONFLICT (name) DO UPDATE
          SET public_key = EXCLUDED.public_key, key_id = EXCLUDED.key_id,
              capabilities = EXCLUDED.capabilities, status = 'active'
        RETURNING node_id
        """,
        (
            name,
            role,
            pool,
            public_key_bytes,
            key_id,
            Json(capabilities or {}),
        ),
    ).fetchone()
    assert row is not None
    node_id: uuid.UUID = row[0]
    return node_id


def lookup_public_key(conn: psycopg.Connection, key_id: str) -> bytes | None:
    row = conn.execute(
        "SELECT public_key FROM ops.nodes WHERE key_id = %s AND status = 'active'", (key_id,)
    ).fetchone()
    return bytes(row[0]) if row else None


def node_id_for_key(conn: psycopg.Connection, key_id: str) -> uuid.UUID | None:
    row = conn.execute("SELECT node_id FROM ops.nodes WHERE key_id = %s", (key_id,)).fetchone()
    return row[0] if row else None


def record_heartbeat(conn: psycopg.Connection, key_id: str) -> None:
    conn.execute("UPDATE ops.nodes SET last_heartbeat_at = now() WHERE key_id = %s", (key_id,))


__all__ = ["lookup_public_key", "node_id_for_key", "record_heartbeat", "register_node"]
