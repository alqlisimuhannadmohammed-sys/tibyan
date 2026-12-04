"""FastAPI dependencies: a per-request DB connection, the optional
bearer-token placeholder identity, and the real `ops.rate_events`-backed
rate limiter (Analysis 3 §4.7.2: "حد المعدّل بتجميع ops.rate_events (دون
Redis)").
"""

from __future__ import annotations

import hashlib
import os
from collections.abc import Iterator
from dataclasses import dataclass

import psycopg
from fastapi import Depends, Header, Request

from tibyan.public_api.errors import InvalidApiTokenError, RateLimitedError

# Placeholder-scheme-only, pending owner review (doc/ASSUMPTIONS.md). Not a
# spec-derived number: a conservative default a real calibration pass
# (doc/PLAN.md's own "معايرة العتبات... المرحلة 10") must replace.
RATE_LIMIT_MAX_REQUESTS = int(os.environ.get("TIBYAN_RATE_LIMIT_MAX_REQUESTS", "10"))
RATE_LIMIT_WINDOW_SECONDS = int(os.environ.get("TIBYAN_RATE_LIMIT_WINDOW_SECONDS", "60"))


def get_conn(request: Request) -> Iterator[psycopg.Connection]:
    """One short-lived `psycopg` connection per request — the same
    no-pool-yet style B7/B8 already used for `agent_api`/`public_api`'s own
    thin skeleton. A real connection pool (e.g. `psycopg_pool`) is an
    explicit open item for whenever this needs to survive real load
    (doc/ASSUMPTIONS.md), not a correctness gap this phase's tests exercise.
    """
    dsn: str = request.app.state.dsn
    with psycopg.connect(dsn, autocommit=True) as conn:
        yield conn


@dataclass(frozen=True)
class CurrentUser:
    user_id: str
    login: str
    role: str


def _fingerprint(token: str) -> bytes:
    return hashlib.sha256(token.encode("utf-8")).digest()


def current_user_optional(
    conn: psycopg.Connection = Depends(get_conn),
    authorization: str | None = Header(default=None),
) -> CurrentUser | None:
    """`None` for an anonymous request — R1's own default (Analysis 3
    §4.7.2: "مجهول مع حدود معدّل وإقرار التفويض"). A present but invalid
    bearer token is a hard 401 (`invalid_api_token`), never a silent
    fall-back to anonymous — a caller that sent a token meant to be
    identified, so a wrong token must say so.
    """
    if authorization is None:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise InvalidApiTokenError()
    row = conn.execute(
        """
        SELECT u.user_id, u.login, u.role
        FROM ops.api_tokens t JOIN core.users u ON u.user_id = t.user_id
        WHERE t.token_fingerprint = %s
        """,
        (_fingerprint(token),),
    ).fetchone()
    if row is None:
        raise InvalidApiTokenError()
    return CurrentUser(user_id=str(row[0]), login=row[1], role=row[2])


def check_rate_limit(conn: psycopg.Connection, *, key: str) -> None:
    """Real sliding-window count against `ops.rate_events` — no Redis, per
    CLAUDE.md. Raises `RateLimitedError` (429) once `key` has recorded
    `RATE_LIMIT_MAX_REQUESTS` events in the last `RATE_LIMIT_WINDOW_SECONDS`;
    otherwise records this attempt and lets the caller proceed. The
    threshold itself is a placeholder (see the module docstring above), the
    counting mechanism is real and spec-named.
    """
    row = conn.execute(
        """
        SELECT count(*) FROM ops.rate_events
        WHERE key = %s AND at > now() - (%s * interval '1 second')
        """,
        (key, RATE_LIMIT_WINDOW_SECONDS),
    ).fetchone()
    count = row[0] if row else 0
    if count >= RATE_LIMIT_MAX_REQUESTS:
        raise RateLimitedError(retry_after_seconds=RATE_LIMIT_WINDOW_SECONDS)
    conn.execute("INSERT INTO ops.rate_events (key) VALUES (%s)", (key,))


# B33: several admins submitting at once is the explicit multi-user
# scenario this cap exists for -- a bound on how many audits may be
# `queued`/`running` AT ONCE across every submitter combined, independent
# of the per-key rate limit above (that one bounds one admin's own
# request RATE; this one bounds the whole pool's concurrent WORK, which a
# handful of different admins each submitting once could exceed without
# any single one of them being rate-limited). A placeholder number, same
# "conservative default pending real calibration" status as
# RATE_LIMIT_MAX_REQUESTS above.
MAX_CONCURRENT_AUDITS = int(os.environ.get("TIBYAN_MAX_CONCURRENT_AUDITS", "20"))


def check_queue_not_full(conn: psycopg.Connection) -> None:
    """Raises `RateLimitedError` (429) -- the closed error vocabulary has
    no separate "queue full" code (I17: never invent a new one; Analysis
    3/6 name exactly the codes in `errors.SPEC_ERROR_CODES`), and
    `rate_limited`'s own real meaning ("بلغتَ حدّ الطلبات المسموح") covers
    this concurrency cap honestly: too much demand right now, try again
    shortly -- once `MAX_CONCURRENT_AUDITS` audits are `queued`/`running`
    at the same time. Otherwise a no-op; never records/consumes anything
    (this is a pure capacity check, not a rate-limited resource of its
    own).
    """
    row = conn.execute(
        "SELECT count(*) FROM core.audits WHERE status IN ('queued', 'running')"
    ).fetchone()
    count = row[0] if row else 0
    if count >= MAX_CONCURRENT_AUDITS:
        raise RateLimitedError(retry_after_seconds=RATE_LIMIT_WINDOW_SECONDS)


def open_targets_enabled() -> bool:
    """B35 (OWNER DECISION, `doc/DECISIONS.md`/`doc/ASSUMPTIONS.md`): `True`
    only when the operator has explicitly set
    `TIBYAN_OPEN_TARGETS_ENABLED=1` in this process's own environment --
    default `False` in code, so the strict `core.authorized_domains`
    allowlist mode (and `tools/authorize_domain.py`) keeps working exactly
    as before for anyone who has not opted in. Read fresh on every call
    (same "no state that could outlive the environment" discipline
    `tibyan_scanner.ssrf`'s own Lab Mode check already uses), never
    cached. This flag ONLY widens WHICH targets `create_audit` will
    accept without a pre-authorized row; it changes nothing about the
    mandatory SSRF/authorization checks the scanner always enforces
    unconditionally, on every connection, regardless of this flag.
    """
    return os.environ.get("TIBYAN_OPEN_TARGETS_ENABLED") == "1"


def rate_limit_key(request: Request, user: CurrentUser | None) -> str:
    if user is not None:
        return f"user:{user.user_id}"
    client = request.client.host if request.client else "unknown"
    return f"anon:{client}"


__all__ = [
    "RATE_LIMIT_MAX_REQUESTS",
    "RATE_LIMIT_WINDOW_SECONDS",
    "CurrentUser",
    "check_rate_limit",
    "check_queue_not_full",
    "MAX_CONCURRENT_AUDITS",
    "open_targets_enabled",
    "current_user_optional",
    "get_conn",
    "rate_limit_key",
]
