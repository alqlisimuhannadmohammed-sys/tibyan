"""`/agent/v1` client — Analysis/Detailed Analysis 3.txt §4.4.7's endpoint
table, implemented against a plain `base_url` (the real deployment listens
behind mTLS per §4.4.7; provisioning that listener is out of scope for this
phase, see `doc/phases/B7-report.md`). Every request is Ed25519-signed
(`protocol.signing`) and every artifact upload carries `X-Content-SHA256`
so the receiving side can reject on mismatch (Analysis 3's own wording:
"يرفض الخادم عند عدم التطابق").

This client has no dependency on `apps/api` (`tibyan`) at all — it only
needs a `base_url` to talk to, matching the `scanner-never-imports-api`
import-linter contract trivially (there is nothing here for it to import).
"""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPSConnection
from typing import Any
from urllib.parse import urlsplit

from tibyan_scanner.protocol.models import (
    CompleteJobRequest,
    EgressEchoResponse,
    FailJobRequest,
    HeartbeatRequest,
    JobClaimRequest,
    JobClaimResponse,
)
from tibyan_scanner.protocol.signing import NodeIdentity, sign_request


class AgentProtocolError(RuntimeError):
    """Raised for any non-2xx response from the agent gateway."""

    def __init__(self, status: int, body: bytes) -> None:
        super().__init__(f"HTTP {status}: {body[:200]!r}")
        self.status = status
        self.body = body


@dataclass(frozen=True)
class ArtifactUploadResult:
    accepted: bool
    sha256_hex: str


class AgentV1Client:
    def __init__(self, base_url: str, identity: NodeIdentity, *, timeout: float = 10.0) -> None:
        self._base = base_url.rstrip("/")
        self._identity = identity
        self._timeout = timeout

    def _request(
        self,
        method: str,
        path: str,
        *,
        body: bytes = b"",
        extra_headers: dict[str, str] | None = None,
    ) -> tuple[int, bytes]:
        parts = urlsplit(self._base)
        conn: HTTPConnection
        if parts.scheme == "https":
            conn = HTTPSConnection(parts.hostname or "", parts.port or 443, timeout=self._timeout)
        else:
            conn = HTTPConnection(parts.hostname or "", parts.port or 80, timeout=self._timeout)
        full_path = f"{parts.path.rstrip('/')}{path}"
        signed = sign_request(self._identity, method=method, path=full_path, body=body)
        headers = {
            "Content-Type": "application/json",
            "Content-Length": str(len(body)),
            **signed.as_headers(),
            **(extra_headers or {}),
        }
        try:
            conn.request(method, full_path, body=body, headers=headers)
            response = conn.getresponse()
            payload = response.read()
            return response.status, payload
        finally:
            conn.close()

    def _request_json(
        self, method: str, path: str, payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        body = json.dumps(payload if payload is not None else {}).encode("utf-8")
        status, response_body = self._request(method, path, body=body)
        if not 200 <= status < 300:
            raise AgentProtocolError(status, response_body)
        return json.loads(response_body.decode("utf-8")) if response_body else {}

    def _request_json_with_retry(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        *,
        attempts: int = 3,
        backoff_seconds: float = 0.5,
    ) -> dict[str, Any]:
        """Same as `_request_json`, but tolerant of a dropped connection.

        B33 scanner-fix: a real, observed failure was the agent_api server
        crashing an in-flight request (an unhandled exception while
        ingesting a real completed bundle) and the TCP connection simply
        closing with no HTTP response -- `http.client` surfaces that as
        `RemoteDisconnected`, and the previous code let it kill the whole
        scanner process, leaving the job stuck forever with nothing left to
        retry it. This retries up to `attempts` times with exponential
        backoff, and -- critically -- `self._request` (called by
        `_request_json`) already opens a brand-new `HTTPConnection`/
        `HTTPSConnection` on every single call (see `_request` above), so
        every retry here is automatically on a fresh socket, never a
        reused, possibly-dead keep-alive connection from a pool (this
        client has no connection pool at all).
        """
        last_exc: Exception | None = None
        for attempt in range(1, attempts + 1):
            try:
                return self._request_json(method, path, payload)
            except OSError as exc:
                # Transport-level failure only (connection reset/refused,
                # dropped mid-response, timed out) -- a real HTTP error
                # response (4xx/5xx) is `AgentProtocolError`, not `OSError`,
                # and must never be blindly retried here (e.g. a 401 from a
                # bad signature, or a real 409 sha mismatch, is not
                # transient and retrying it would just repeat the same
                # rejection).
                last_exc = exc
                if attempt == attempts:
                    break
                time.sleep(backoff_seconds * (2 ** (attempt - 1)))
        assert last_exc is not None
        raise last_exc

    def heartbeat(self, request: HeartbeatRequest) -> None:
        self._request_json("POST", "/heartbeat", request.to_dict())

    def claim_job(self, request: JobClaimRequest) -> JobClaimResponse | None:
        data = self._request_json("POST", "/jobs/claim", request.to_dict())
        if not data:
            return None
        return JobClaimResponse.from_dict(data)

    def job_heartbeat(self, job_id: str) -> None:
        self._request_json("POST", f"/jobs/{job_id}/heartbeat")

    def upload_artifact(self, job_id: str, name: str, content: bytes) -> ArtifactUploadResult:
        sha256_hex = hashlib.sha256(content).hexdigest()
        status, response_body = self._request(
            "PUT",
            f"/jobs/{job_id}/artifacts/{name}",
            body=content,
            extra_headers={"X-Content-SHA256": sha256_hex},
        )
        if status == 409:
            return ArtifactUploadResult(accepted=False, sha256_hex=sha256_hex)
        if not 200 <= status < 300:
            raise AgentProtocolError(status, response_body)
        return ArtifactUploadResult(accepted=True, sha256_hex=sha256_hex)

    def complete_job(self, job_id: str, request: CompleteJobRequest) -> None:
        # B33 scanner-fix: idempotent + retried. `idempotency_key` is
        # deterministic per job (a stable namespaced UUID5 of the job id,
        # never a fresh `uuid4()` per call) so every retry of the *same*
        # logical completion carries the *same* key -- the server-side
        # fencing (`ops.jobs` UPDATE ... WHERE status='running'`, see
        # `PostgresQueue.complete`) already makes a resent POST for an
        # already-completed job a safe no-op (`{"ok": false}`, nothing
        # re-ingested), and this key is additionally recorded in the
        # completed bundle's own `result_ref` for audit-trail purposes.
        payload = request.to_dict()
        payload["idempotency_key"] = str(uuid.uuid5(uuid.NAMESPACE_URL, f"complete:{job_id}"))
        self._request_json_with_retry("POST", f"/jobs/{job_id}/complete", payload)

    def fail_job(self, job_id: str, request: FailJobRequest) -> None:
        self._request_json("POST", f"/jobs/{job_id}/fail", request.to_dict())

    def egress_echo(self) -> EgressEchoResponse:
        data = self._request_json("GET", "/egress-echo")
        return EgressEchoResponse.from_dict(data)


__all__ = ["AgentProtocolError", "AgentV1Client", "ArtifactUploadResult"]
