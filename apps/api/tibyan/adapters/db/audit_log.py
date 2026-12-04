"""OPS-04 (Analysis/Detailed Analysis 1.txt §2.4 catalog row: "سجل تدقيق
داخلي (من فحص ماذا ومتى)") — the real writer for `ops.audit_log`
(`id, at, actor, action, subject, detail jsonb`, `apps/api/migrations/sql/
0005_ops.sql`, built in B3, zero writer anywhere in the application until
this phase, `doc/OPEN_QUESTIONS.md`).

`ops.audit_log` is append-only by the database itself (`ops.forbid_mutation`
BEFORE UPDATE/DELETE/TRUNCATE trigger, same as `evid.*`'s chain tables and
`ops.purge_log`) — this module's only job is the one real INSERT path; it
never attempts UPDATE/DELETE, and a test in `apps/api/tests/db/
test_ops_audit_log.py` proves the trigger itself rejects both regardless.

This is a thin I/O adapter, not domain logic (G6: there is no decision to
make here — "write exactly what the caller already decided happened", not
"decide what should be logged" — so this belongs in `adapters`, not
`domain`, matching the layering CLAUDE.md fixes).
"""

from __future__ import annotations

from typing import Any

import psycopg
from psycopg.types.json import Json


def write_audit_log(
    conn: psycopg.Connection,
    *,
    actor: str,
    action: str,
    subject: str | None = None,
    detail: dict[str, Any] | None = None,
) -> None:
    """Append one `ops.audit_log` row. `actor` is a free-text identifier the
    caller already knows how to produce honestly for its own code path
    (e.g. `f"user:{user_id}"` or the literal `"anonymous"` for an
    unauthenticated request, `"system:retention"` for the maintenance
    purge job below) — this module invents no actor identity of its own.
    """
    conn.execute(
        "INSERT INTO ops.audit_log (actor, action, subject, detail) VALUES (%s, %s, %s, %s)",
        (actor, action, subject, Json(detail if detail is not None else {})),
    )


__all__ = ["write_audit_log"]
