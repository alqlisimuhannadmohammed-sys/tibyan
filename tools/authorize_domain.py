#!/usr/bin/env python3
"""B30 §1 — operator-only domain authorization tool.

Records ONE operator authorization decision in `core.authorized_domains`
(`apps/api/migrations/sql/0002_core.sql:39` — `etld1, basis, authorized_by,
expires_at`), the exact gate `tibyan.public_api.routes_audits.create_audit`'s
`mode='live'` branch already checks before enqueueing anything
(`TargetBlockedError`, 403 `target_blocked`, on a miss). Also writes a real
`ops.audit_log` row (`tibyan.adapters.db.audit_log.write_audit_log` — the
one real writer for that table, B3/OPS-04) so every authorization decision
is itself auditable.

**There is deliberately no public API endpoint for this** (B30 §1, security
decision): a general "add an authorized domain" HTTP route would let any
caller who can reach the public API point the scanner at an arbitrary host,
defeating the whole purpose of an allow-list gate. This is an operator-run
CLI script against the real control-plane PostgreSQL directly — the only
way a domain enters `core.authorized_domains` — mirroring
`tools/register_scan_node.py`'s own conventions (DSN resolution, argparse,
no mock DB).

**This tool does NOT verify domain ownership in any way** — no DNS TXT
record check, no email verification, nothing. `--basis`/`--authorized-by`
are free text the operator supplies; this script trusts them completely.
A row this tool writes records "I, this named operator, authorize scanning
this domain, for this stated reason" — nothing more.

Usage:
    uv run python tools/authorize_domain.py \\
        --domain www.example.com \\
        --basis "owner_request: ticket TIB-123" \\
        --authorized-by "operator:jane" \\
        --expires-in-days 30
    # or, for an authorization the operator explicitly wants indefinite:
    uv run python tools/authorize_domain.py \\
        --domain www.example.com --basis "..." --authorized-by "..." --no-expiry

Re-running for the same computed eTLD+1 does NOT silently overwrite the
existing row (`etld1` is this table's primary key) — it refuses with a
clear message pointing at `--update`, the same "re-running does the right
explicit thing, never a surprise" discipline `register_scan_node.py` (an
idempotent `ON CONFLICT DO UPDATE`) and this tool's own `--update` flag
both follow.
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import UTC, datetime, timedelta

# Same convention as tools/register_scan_node.py / tools/
# check_db_banned_columns.py: run from the repo root with `apps/api`
# installed (`uv run python tools/authorize_domain.py`) — no sys.path hack.
import psycopg
from psycopg.errors import UniqueViolation

from tibyan.adapters.db.audit_log import write_audit_log
from tibyan_common.etld1 import etld1 as compute_etld1


class DomainAlreadyAuthorizedError(Exception):
    def __init__(self, etld1: str) -> None:
        self.etld1 = etld1
        super().__init__(
            f"{etld1!r} is already authorized (core.authorized_domains.etld1 is a primary "
            "key, so this would be a silent double-insert) — re-run with --update to change "
            "its basis/authorized_by/expires_at explicitly, or leave the existing row as-is."
        )


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--domain",
        required=True,
        help="the domain to authorize (any hostname; its real eTLD+1 is computed and "
        "stored, not the raw input verbatim)",
    )
    parser.add_argument(
        "--basis",
        required=True,
        help="free-text basis for this authorization (core.authorized_domains.basis's "
        "existing semantics, e.g. 'owner_request', 'consent_form:2026-01-15') — "
        "required, never guessed",
    )
    parser.add_argument(
        "--authorized-by",
        required=True,
        help="an identifiable operator string (core.authorized_domains.authorized_by and "
        "ops.audit_log.actor, e.g. 'operator:jane' or an email) — required, never guessed "
        "or left anonymous",
    )
    expiry_group = parser.add_mutually_exclusive_group(required=True)
    expiry_group.add_argument(
        "--expires-in-days",
        type=int,
        default=None,
        help="this authorization expires N days from now (core.authorized_domains."
        "expires_at) — must be a positive integer",
    )
    expiry_group.add_argument(
        "--no-expiry",
        action="store_true",
        help="this authorization never expires (expires_at = NULL) — an explicit opt-in, "
        "never this tool's silent default",
    )
    parser.add_argument(
        "--update",
        action="store_true",
        help="if this eTLD+1 is already authorized, update its basis/authorized_by/"
        "expires_at in place instead of refusing (etld1 is a primary key, so a second "
        "authorization for the same domain is necessarily an UPDATE-or-conflict situation, "
        "never a silent second row)",
    )
    parser.add_argument(
        "--dsn",
        default=os.environ.get("TIBYAN_MIGRATE_DATABASE_URL") or os.environ.get("DATABASE_URL"),
        help="control-plane PostgreSQL DSN (default: $TIBYAN_MIGRATE_DATABASE_URL or "
        "$DATABASE_URL)",
    )
    args = parser.parse_args(argv)
    if args.expires_in_days is not None and args.expires_in_days <= 0:
        parser.error("--expires-in-days must be a positive integer")
    if not args.dsn:
        parser.error("no DSN given and neither TIBYAN_MIGRATE_DATABASE_URL nor DATABASE_URL is set")
    if not args.basis.strip():
        parser.error("--basis must not be blank")
    if not args.authorized_by.strip():
        parser.error("--authorized-by must not be blank")
    if not args.domain.strip():
        parser.error("--domain must not be blank")
    return args


def authorize_domain(
    conn: psycopg.Connection,
    *,
    domain: str,
    basis: str,
    authorized_by: str,
    expires_at: datetime | None,
    update: bool,
) -> tuple[str, bool]:
    """Insert (or, with `update=True`, upsert) one `core.authorized_domains`
    row, and append one real `ops.audit_log` row for the decision
    (`action="domain_authorized"`/`"domain_authorization_updated"`).
    Returns `(etld1, was_update)`. Raises `DomainAlreadyAuthorizedError` on a
    conflict when `update` is `False` — never a raw `psycopg.errors.
    UniqueViolation` reaching the operator, and never a silent overwrite
    either.
    """
    host = domain.strip().lower()
    if not host:
        raise ValueError("domain must not be blank")
    target_etld1 = compute_etld1(host)
    detail = {
        "input_domain": host,
        "basis": basis,
        "expires_at": expires_at.isoformat() if expires_at is not None else None,
    }
    if update:
        # Checked BEFORE the upsert runs — the real "did this row already
        # exist" fact for the operator's own confirmation message and the
        # audit-log action name, not guessed after the fact (by the time
        # `ON CONFLICT` has run, the row always exists either way).
        with conn.transaction():
            existed_before = conn.execute(
                "SELECT 1 FROM core.authorized_domains WHERE etld1 = %s", (target_etld1,)
            ).fetchone()
            conn.execute(
                """
                INSERT INTO core.authorized_domains (etld1, basis, authorized_by, expires_at)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (etld1) DO UPDATE
                  SET basis = EXCLUDED.basis,
                      authorized_by = EXCLUDED.authorized_by,
                      expires_at = EXCLUDED.expires_at
                """,
                (target_etld1, basis, authorized_by, expires_at),
            )
            was_update = existed_before is not None
            write_audit_log(
                conn,
                actor=authorized_by,
                action="domain_authorization_updated" if was_update else "domain_authorized",
                subject=target_etld1,
                detail=detail,
            )
        return target_etld1, was_update
    try:
        with conn.transaction():
            conn.execute(
                "INSERT INTO core.authorized_domains (etld1, basis, authorized_by, expires_at) "
                "VALUES (%s, %s, %s, %s)",
                (target_etld1, basis, authorized_by, expires_at),
            )
            write_audit_log(
                conn,
                actor=authorized_by,
                action="domain_authorized",
                subject=target_etld1,
                detail=detail,
            )
        return target_etld1, False
    except UniqueViolation as exc:
        raise DomainAlreadyAuthorizedError(target_etld1) from exc


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    expires_at: datetime | None
    if args.no_expiry:
        expires_at = None
    else:
        expires_at = datetime.now(UTC) + timedelta(days=args.expires_in_days)

    target_etld1_preview = compute_etld1(args.domain.strip().lower())
    expires_display = "NULL (never expires)" if expires_at is None else expires_at.isoformat()
    print(
        "about to authorize:\n"
        f"  input domain:    {args.domain!r}\n"
        f"  computed eTLD+1: {target_etld1_preview!r}\n"
        f"  basis:           {args.basis!r}\n"
        f"  authorized_by:   {args.authorized_by!r}\n"
        f"  expires_at:      {expires_display}\n"
        "  NOTE: this tool records an authorization decision only — it does NOT verify "
        "domain ownership in any way (no DNS/email check). That judgment is entirely yours."
    )

    with psycopg.connect(args.dsn, autocommit=True) as conn:
        try:
            target_etld1, was_update = authorize_domain(
                conn,
                domain=args.domain,
                basis=args.basis,
                authorized_by=args.authorized_by,
                expires_at=expires_at,
                update=args.update,
            )
        except DomainAlreadyAuthorizedError as exc:
            print(f"refused: {exc}", file=sys.stderr)
            return 2

    verb = "updated" if was_update else "inserted"
    print(
        f"authorized ({verb}): etld1={target_etld1!r} basis={args.basis!r} "
        f"authorized_by={args.authorized_by!r} "
        f"expires_at={'NULL' if expires_at is None else expires_at.isoformat()!r} "
        "(ops.audit_log row written)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
