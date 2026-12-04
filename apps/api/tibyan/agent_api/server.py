"""The real server side of `/agent/v1` (Analysis/Detailed Analysis 3.txt
§4.4.7's endpoint table), backed by the real `ops.jobs` Postgres queue
(`tibyan.adapters.queue.postgres_queue.PostgresQueue`) — the production
counterpart B7's own reference test double
(`apps/scanner/tests/_agent_v1_test_server.py`) explicitly said did not
exist yet ("ليس التنفيذ الإنتاجي — الإنتاجي الحقيقي ينتمي لـ apps/api's
agent_api... لم يُبنَ في هذه المرحلة"). That test double is still only a
test double: in-memory `ServerState`, no database. This module is the real
one: every `/agent/v1` call opens a real PostgreSQL connection and reads/
writes `ops.nodes`/`ops.jobs`/`core.audit_stages`/`evid.*` for real.

Ed25519 verification (`tibyan_common.signing.verify_signature`) is
performed against `ops.nodes.public_key`, looked up by the request's
`X-Node-Key-Id` header — not a process-local dict — so an unregistered key
or a bad signature is rejected with 401 exactly as B7's client-side tests
already proved against the test double, and `X-Content-SHA256` mismatch on
an artifact upload is rejected with 409, identically.

Transport: plain HTTP (`ThreadingHTTPServer`, same as the B7 reference
server). Real mTLS is explicitly out of scope for this phase — the same
disclosed gap B7 already recorded (`doc/DECISIONS.md#D-ENG-B7-4`'s sibling
note on mTLS): the Ed25519 application-layer signature is the real,
tested security boundary this phase implements and proves; TLS termination
in front of it is an infrastructure concern for deployment, not for this
protocol module.
"""

from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import psycopg
from cryptography.exceptions import InvalidSignature

from tibyan.adapters.db.audit_secrets import get_fp_key_hex
from tibyan.adapters.queue.postgres_queue import PostgresQueue
from tibyan.agent_api.nodes import lookup_public_key, node_id_for_key, record_heartbeat
from tibyan.agent_api.stage_hooks import on_job_completed, on_job_failed
from tibyan_common.signing import (
    SignatureVerificationError,
    public_key_from_bytes,
    verify_signature,
)

QUEUE = PostgresQueue()


class AgentApiError(RuntimeError):
    def __init__(self, status: int, code: str, detail: str = "") -> None:
        super().__init__(f"{status} {code}: {detail}")
        self.status = status
        self.code = code
        self.detail = detail


@dataclass
class Dispatcher:
    """The transport-independent request handler — easy to unit-test
    without opening a real socket, and reused by the real
    `BaseHTTPRequestHandler` below.
    """

    dsn: str
    egress_ip_override: str | None = None

    def _connect(self) -> psycopg.Connection:
        return psycopg.connect(self.dsn, autocommit=True)

    def _verify(
        self,
        conn: psycopg.Connection,
        *,
        method: str,
        path: str,
        headers: dict[str, str],
        body: bytes,
    ) -> str:
        key_id = headers.get("X-Node-Key-Id")
        timestamp = headers.get("X-Node-Timestamp")
        signature_hex = headers.get("X-Node-Signature")
        if not key_id or not timestamp or not signature_hex:
            raise AgentApiError(401, "signature_missing")
        raw_public_key = lookup_public_key(conn, key_id)
        if raw_public_key is None:
            raise AgentApiError(401, "unregistered_key")
        try:
            public_key = public_key_from_bytes(raw_public_key)
            verify_signature(
                public_key,
                method=method,
                path=path,
                body=body,
                timestamp=timestamp,
                signature_hex=signature_hex,
            )
        except (SignatureVerificationError, InvalidSignature, ValueError) as exc:
            raise AgentApiError(401, "signature_invalid", str(exc)) from exc
        return key_id

    def handle(
        self, method: str, path: str, headers: dict[str, str], body: bytes
    ) -> tuple[int, bytes, dict[str, str]]:
        with self._connect() as conn:
            try:
                key_id = self._verify(conn, method=method, path=path, headers=headers, body=body)
            except AgentApiError as exc:
                return exc.status, json.dumps({"code": exc.code}).encode(), {}
            try:
                status, payload = self._route(conn, method, path, body, key_id, headers)
            except AgentApiError as exc:
                return exc.status, json.dumps({"code": exc.code, "detail": exc.detail}).encode(), {}
            return status, json.dumps(payload).encode(), {}

    def _route(
        self,
        conn: psycopg.Connection,
        method: str,
        path: str,
        body: bytes,
        key_id: str,
        headers: dict[str, str],
    ) -> tuple[int, dict[str, Any]]:
        parts = [p for p in path.split("?")[0].split("/") if p]

        if method == "POST" and parts == ["heartbeat"]:
            record_heartbeat(conn, key_id)
            return 200, {"ok": True}

        if method == "POST" and parts == ["jobs", "claim"]:
            payload = json.loads(body.decode("utf-8")) if body else {}
            pools = tuple(payload.get("pools") or ("any",))
            record = QUEUE.claim(
                conn,
                queue=payload.get("queue", "capture"),
                pools=pools,
                worker_id=f"node:{key_id}",
                lease_seconds=120,
            )
            if record is None:
                return 200, {}
            job_payload = record.payload
            # Stage 1 quick-fix #8: the real per-audit key generated by
            # `run_validate_target` (`tibyan.worker.stages`) and stored in
            # `ops.audit_secrets`, looked up live by `record.audit_id` for
            # every claim — not a static placeholder. `None` only once
            # `evid.seal_evidence()` has already deleted the row (sealed
            # audits should not still be handing out capture jobs) or for a
            # job that somehow carries no `audit_id` at all; the `"00" * 32`
            # fallback is kept only for that disclosed edge case, never the
            # normal path anymore.
            fp_key_hex = get_fp_key_hex(conn, record.audit_id) if record.audit_id else None
            return 200, {
                "job_id": record.job_id,
                "stage": record.stage,
                "target_url": job_payload.get("target_url", ""),
                "scan_profile_id": job_payload.get("scan_profile_id", "sa_visitor_v1"),
                "fp_key_hex": fp_key_hex if fp_key_hex is not None else "00" * 32,
                "authorization": {
                    "origin_etld1": job_payload.get("origin_etld1", ""),
                    "allow_discovered_third_parties": job_payload.get(
                        "allow_discovered_third_parties", True
                    ),
                },
                # B29 Part A1: generic passthrough of the rest of this job's
                # own payload (`tibyan.worker.stages.run_validate_target`'s
                # `payload_for("fetch_policy")`) — e.g. `site_url`/
                # `discover_policy_link`/`max_body_bytes` — so a new
                # stage-specific parameter never requires widening this
                # endpoint's own fixed response shape again.
                "stage_params": job_payload,
            }

        if method == "POST" and len(parts) == 3 and parts[0] == "jobs" and parts[2] == "heartbeat":
            job_id = parts[1]
            ok = QUEUE.heartbeat(conn, job_id=job_id, worker_id=f"node:{key_id}", lease_seconds=120)
            return 200, {"ok": ok}

        if method == "PUT" and len(parts) == 4 and parts[0] == "jobs" and parts[2] == "artifacts":
            job_id, name = parts[1], parts[3]
            declared = headers.get("X-Content-SHA256", "")
            actual = hashlib.sha256(body).hexdigest()
            if declared.lower() != actual.lower():
                raise AgentApiError(409, "sha256_mismatch")
            # Disclosed scope: no persistent blob store (MinIO) this phase —
            # upload metadata is accepted and acknowledged for real (sha256
            # verified against the real body), the bytes themselves are not
            # retained server-side. The scanner-side test harness keeps its
            # own copy and hands the *reduced* facts to /complete's bundle,
            # which is what this phase's pipeline actually consumes.
            _ = (job_id, name)
            return 200, {"ok": True, "sha256_hex": actual}

        if method == "POST" and len(parts) == 3 and parts[0] == "jobs" and parts[2] == "complete":
            job_id = parts[1]
            payload = json.loads(body.decode("utf-8")) if body else {}
            bundle = payload.get("bundle", {})
            # B33 scanner-fix: `QUEUE.complete()` (marks the `ops.jobs` row
            # 'succeeded', fenced on `status='running'`) and `on_job_completed()`
            # (the real evid.*/core.* ingest for that same bundle) MUST commit
            # or roll back together. Previously these ran as two separate
            # autocommit statements: if `on_job_completed` raised (as it did
            # for real, see `.local-run/agent_api.log`'s own
            # `NumericValueOutOfRange`), the job was already permanently
            # 'succeeded' with none of its evidence ever ingested and no
            # DAG-join ever enqueued -- a real audit stuck "queued" forever
            # with no way for any retry to ever fix it, since the job's own
            # fencing (`status='running'`) means a retried `/complete` POST
            # just finds `ok=False` and silently no-ops. Wrapping both calls
            # in one transaction makes a mid-ingest failure leave the job
            # exactly as it was before this request (still 'running', lease
            # intact) so the *existing* lease-expiry reaper, or a scanner
            # retry of this same POST once the real cause is fixed, can
            # still complete it for real -- never a silent, permanent, half
            # -done "succeeded".
            with conn.transaction():
                ok = QUEUE.complete(
                    conn, job_id=job_id, worker_id=f"node:{key_id}", result_ref=bundle
                )
                if ok:
                    node_id = node_id_for_key(conn, key_id)
                    on_job_completed(conn, job_id=job_id, bundle=bundle, node_id=node_id)
            return 200, {"ok": ok}

        if method == "POST" and len(parts) == 3 and parts[0] == "jobs" and parts[2] == "fail":
            job_id = parts[1]
            payload = json.loads(body.decode("utf-8")) if body else {}
            code = payload.get("code", "agent_error")
            ok = QUEUE.fail(
                conn, job_id=job_id, worker_id=f"node:{key_id}", error={"code": code}, retry=False
            )
            if ok:
                with conn.transaction():
                    on_job_failed(conn, job_id=job_id, code=code)
            return 200, {"ok": ok}

        if method == "GET" and parts == ["egress-echo"]:
            ip = self.egress_ip_override or headers.get("X-Real-Remote-Addr", "127.0.0.1")
            return 200, {"observed_ip": ip}

        raise AgentApiError(404, "not_found")


def make_agent_api_server(
    dsn: str, *, host: str = "127.0.0.1", port: int = 0
) -> ThreadingHTTPServer:
    dispatcher = Dispatcher(dsn=dsn)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args: object) -> None:
            pass

        def _read_body(self) -> bytes:
            length = int(self.headers.get("Content-Length", 0) or 0)
            return self.rfile.read(length) if length else b""

        def _dispatch(self) -> None:
            body = self._read_body()
            headers = {k: v for k, v in self.headers.items()}
            headers["X-Real-Remote-Addr"] = self.client_address[0]
            try:
                status, response_body, extra = dispatcher.handle(
                    self.command, self.path, headers, body
                )
            except Exception as exc:  # noqa: BLE001
                # B33 scanner-fix: a completely real, observed failure mode
                # was an *unhandled* exception inside `dispatcher.handle`
                # (e.g. `psycopg.errors.NumericValueOutOfRange` from a real
                # oversized captured value, `.local-run/agent_api.log`)
                # propagating all the way up through
                # `socketserver.BaseRequestHandler` with no response ever
                # sent -- the client (`tibyan_scanner`'s plain
                # `http.client.HTTPConnection`) then sees the TCP connection
                # simply close, which `http.client` reports as
                # `RemoteDisconnected: Remote end closed connection without
                # response`. A real bug must always come back as a real,
                # well-formed HTTP error (so a client-side retry or
                # idempotency check has something to act on), never as a
                # silently dropped socket.
                status = 500
                response_body = json.dumps(
                    {"code": "internal_error", "detail": str(exc)}
                ).encode("utf-8")
                extra = {}
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_body)))
            for k, v in extra.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(response_body)

        def do_POST(self) -> None:  # noqa: N802
            self._dispatch()

        def do_PUT(self) -> None:  # noqa: N802
            self._dispatch()

        def do_GET(self) -> None:  # noqa: N802
            self._dispatch()

    return ThreadingHTTPServer((host, port), Handler)


def run_in_background(server: ThreadingHTTPServer) -> threading.Thread:
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return thread


__all__ = ["AgentApiError", "Dispatcher", "make_agent_api_server", "run_in_background"]
