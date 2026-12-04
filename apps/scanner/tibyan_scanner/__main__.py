"""B28 — the real scanner daemon: `python -m tibyan_scanner`.

Every piece this loop calls was already built and proven correct
in-process by two existing end-to-end tests
(`apps/api/tests/db/test_lab_pipeline_e2e.py`'s `_run_scanner_agent` and
`apps/api/tests/db/test_b24_browser_capture_pipeline_e2e.py`'s
`_run_real_browser_scanner_agent`) — this module is the first place that
same claim-dispatch-complete loop runs as its own long-lived, separate OS
process talking to a real `agent_api` server over `/agent/v1` only, instead
of being called directly inside a test function. No database import, no
import of `tibyan` (apps/api) anywhere in this module or anything it calls
— `.importlinter#scanner-never-imports-api` is enforced structurally (there
is nothing here *to* import from `tibyan`), not merely by convention.

**Per iteration:** `claim` one `queue='capture'` job for this node's own
`pools` -> dispatch by `stage` (heartbeating in the background while the
real work runs) -> `complete`/`fail`. An idle claim (queue empty) sleeps
briefly and tries again. SIGINT/SIGTERM set a stop flag checked between
jobs — the current job (if any) is always allowed to finish or fail
cleanly first; nothing is force-aborted mid-capture.

**`fetch_policy` (B29 Part A, superseding B28's "deliberately raw" stub):**
`capture.policy_fetch.fetch_policy_document` now does real link discovery
(when no `policy_url` is given), a real response-size cap + PDF rejection,
real HTML→clean-text extraction (`tibyan_common.html_to_text`), a real
Chromium-rendered fallback for JS-shell pages, and real ar/en language
detection — handed to `/jobs/{id}/complete` as
`tibyan.agent_api.stage_hooks.on_job_completed` now expects
(`text_original`/`http_status`/`final_url`/`lang`/`source`/`fetch_method`/
`detail`).

**`run_sessions` is a real headless-Chromium capture** behind the real I8
gate (`capture.browser_session.run_browser_session`), turned into a real
signed `CaptureBundle` (`capture.bundle.build_capture_bundle`,
`capture_kind="browser_v1"`) using the real per-audit `fp_key_hex`
`/jobs/claim` now returns (Stage-1 quick-fix #8/`tibyan.adapters.db.
audit_secrets`), then uploaded via `complete_job` — exactly the shape
`test_b24_browser_capture_pipeline_e2e.py` already proved end to end, now
reachable from a real separate process.

I8 (target authorization) is enforced entirely by the pre-existing gates
this loop calls (`fetch_gate.guarded_fetch`/`authorization.
TargetAuthorization`, both unmodified) — this loop only builds the
`TargetAuthorization` object from what `/jobs/claim` already returned, it
never second-guesses or duplicates that logic.

I7: nothing in this module ever logs a raw cookie/storage/fp_key value —
only stage names, counts, and the closed `FAIL_CODES` vocabulary
(`protocol.models.FAIL_CODES`) on failure.
"""

from __future__ import annotations

import contextlib
import json
import os
import signal
import sys
import threading
import uuid
from datetime import UTC, datetime
from urllib.parse import urlsplit

from tibyan_common.node_identity_file import load_node_identity
from tibyan_common.signing import NodeIdentity
from tibyan_scanner.authorization import AuthorizationError, TargetAuthorization
from tibyan_scanner.capture.bundle import build_capture_bundle
from tibyan_scanner.capture.policy_fetch import (
    PolicyFormatUnsupportedError,
    PolicyNotFoundError,
    fetch_policy_document,
)
from tibyan_scanner.fetch_gate import ResponseTooLargeError
from tibyan_scanner.protocol.client import AgentProtocolError, AgentV1Client
from tibyan_scanner.protocol.models import (
    CompleteJobRequest,
    FailJobRequest,
    JobClaimRequest,
    JobClaimResponse,
)
from tibyan_scanner.redaction import FpKeyScope
from tibyan_scanner.ssrf import (
    REASON_BAD_SCHEME,
    REASON_BLOCKED_ADDRESS,
    REASON_DNS_FAILURE,
    REASON_LAB_HOST_MODE_DISABLED,
    REASON_OWN_HOST_BLOCKED,
    REASON_TOO_MANY_REDIRECTS,
    LabResolver,
    SSRFBlockedError,
)

DEFAULT_KEY_FILE = ".local-run/scanner-node.key"
DEFAULT_AGENT_API_HOST = "127.0.0.1"
DEFAULT_AGENT_API_PORT = "8100"
DEFAULT_POLL_SECONDS = 2.0
JOB_HEARTBEAT_SECONDS = 15.0

_STOP = threading.Event()


def _handle_signal(signum: int, _frame: object) -> None:
    name = signal.Signals(signum).name
    print(f"tibyan_scanner: إشارة {name} — إيقاف نظيف بعد انتهاء المهمة الحالية.", flush=True)
    _STOP.set()


def _build_lab_resolver() -> LabResolver | None:
    """Every real lab scenario this project's own tests serve (B6's
    generator) maps every `*.lab` host used in one run to a single real
    local HTTP server, differentiated by its own `Host` header — the exact
    pattern `test_lab_pipeline_e2e.py`/`test_b24_browser_capture_pipeline_
    e2e.py`'s own `_make_lab_site_server` already use. `TIBYAN_LAB_HTTP_PORT`
    is that one server's real port; unset means "no lab mapping declared",
    which correctly makes `ssrf.resolve_and_pin` fail closed
    (`REASON_DNS_FAILURE`) for any `*.lab` host rather than guessing one.

    B31 Part A: `TIBYAN_LAB_HOST_PORT_MAP` (optional, a JSON object of
    `{"host": port}`) lets one run declare DIFFERENT real local servers for
    different `*.lab` hosts in the SAME scenario — needed for
    `test_b30_scenarios_ab_live_process_e2e.py`'s own real third-party-
    cookie scenario, whose tracker host must be a genuinely separate real
    HTTPS server (a real `SameSite=None; Secure` cookie needs a real TLS
    connection; the shared first-party site stays plain HTTP) rather than
    the same single server the simpler scenarios still use. A host missing
    from the map falls back to the single-server default above, so every
    existing caller that never sets this variable is completely unaffected.
    """
    port_raw = os.environ.get("TIBYAN_LAB_HTTP_PORT")
    host_port_map_raw = os.environ.get("TIBYAN_LAB_HOST_PORT_MAP")
    host_port_map: dict[str, int] = {}
    if host_port_map_raw:
        try:
            parsed = json.loads(host_port_map_raw)
            host_port_map = {str(k): int(v) for k, v in parsed.items()}
        except (ValueError, TypeError, AttributeError):
            host_port_map = {}
    if not port_raw and not host_port_map:
        return None
    lab_host = os.environ.get("TIBYAN_LAB_HTTP_HOST", "127.0.0.1")
    default_port = int(port_raw) if port_raw else None

    def _resolve(host: str) -> tuple[str, int] | None:
        if host in host_port_map:
            return (lab_host, host_port_map[host])
        if default_port is not None:
            return (lab_host, default_port)
        return None

    resolver: LabResolver = _resolve
    return resolver


def _map_exception_to_fail_code(exc: Exception) -> str:
    """Closed-vocabulary classification (I17: reuse `FAIL_CODES`, never
    invent a looser ad-hoc one) for whatever this loop's real work raised —
    "fail with a closed code, never swallow silently" is an explicit B28
    requirement, this is the one place that rule is enforced.
    """
    if isinstance(exc, SSRFBlockedError):
        if exc.reason == REASON_DNS_FAILURE:
            return "dns_failure"
        if exc.reason in (
            REASON_BLOCKED_ADDRESS,
            REASON_BAD_SCHEME,
            REASON_LAB_HOST_MODE_DISABLED,
            REASON_OWN_HOST_BLOCKED,
            REASON_TOO_MANY_REDIRECTS,
        ):
            return "target_forbidden"
        return "agent_error"
    if isinstance(exc, AuthorizationError):
        return "target_forbidden"
    # B29 Part A1: real, honest `fetch_policy`-specific failure modes — a
    # discovery/format/size problem is never folded into the generic
    # `agent_error` catch-all once it has its own closed code to report.
    if isinstance(exc, PolicyNotFoundError):
        return "policy_not_found"
    if isinstance(exc, PolicyFormatUnsupportedError):
        return "policy_format_unsupported"
    if isinstance(exc, ResponseTooLargeError):
        return "response_too_large"
    if isinstance(exc, TimeoutError):
        return "nav_timeout"
    message = str(exc).lower()
    if "timeout" in message:
        return "nav_timeout"
    if "net::err_connection_refused" in message or "connection" in message:
        return "connection_reset"
    return "agent_error"


class _JobHeartbeat:
    """Sends `/jobs/{id}/heartbeat` on a background thread while the real
    capture work for that job runs on the main thread — the explicit B28
    requirement ("heartbeat أثناء التنفيذ"). Stopped unconditionally (even
    on an exception) by the caller's own `finally` block.
    """

    def __init__(self, client: AgentV1Client, job_id: str) -> None:
        self._client = client
        self._job_id = job_id
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        while not self._stop.wait(JOB_HEARTBEAT_SECONDS):
            # A missed heartbeat must never crash the job.
            with contextlib.suppress(Exception):
                self._client.job_heartbeat(self._job_id)

    def __enter__(self) -> _JobHeartbeat:
        self._thread.start()
        return self

    def __exit__(self, *exc_info: object) -> None:
        self._stop.set()
        self._thread.join(timeout=5.0)


def _run_fetch_policy(
    job: JobClaimResponse, *, authorization: TargetAuthorization, lab_resolver: LabResolver | None
) -> dict[str, object]:
    """B29 Part A: real policy-document acquisition (`capture.policy_fetch.
    fetch_policy_document`) — supersedes the B8-era "deliberately raw"
    pass-through this function's own prior docstring described (no HTML→text
    extraction, no discovery, no size cap). `policy_url`/`site_url` come
    from `job.stage_params` (the full `ops.jobs.payload`,
    `tibyan.worker.stages.run_validate_target`'s own `payload_for`) rather
    than the single dedicated `job.target_url` field, since a `policy_url`
    may legitimately be absent (A1's discovery path).
    """
    result = fetch_policy_document(
        policy_url=job.stage_params.get("policy_url") or None,
        site_url=job.stage_params.get("site_url") or None,
        authorization=authorization,
        lab_resolver=lab_resolver,
    )
    return {
        "text_original": result.text_original,
        "http_status": result.http_status,
        "final_url": result.final_url,
        "lang": result.lang,
        "source": result.source,
        "fetch_method": result.fetch_method,
        "detail": result.detail,
    }


def _run_sessions_job(
    job: JobClaimResponse,
    *,
    authorization: TargetAuthorization,
    lab_resolver: LabResolver | None,
    identity: NodeIdentity,
) -> dict[str, object]:
    # Local import: importing `tibyan_scanner.capture` must never require a
    # real Chromium install (`capture.browser_session`'s own module
    # docstring) — only actually calling this function does.
    from tibyan_scanner.capture.browser_session import run_browser_session

    # B30 Part G fix: `tibyan.worker.stages.run_validate_target`'s own
    # `sub_payload` already puts the real `consent_state`/`repetition_no`
    # for THIS sub-job straight into `job.stage_params` (same mechanism
    # `_run_fetch_policy` above already reads `policy_url`/`site_url`
    # from) — this used to be re-derived from the URL's `?consent=` query
    # string instead, which only ever worked for the lab fixture sites
    # that are built to honor that trick. B30 removed that trick for the
    # live path's real `target_url` (it would silently lie about which
    # consent state a real site actually saw), which left every live
    # session's real consent_state misread as "after_reject" here
    # (`"before" in query` is False for a query-string-less URL) — found
    # live, via a real run that produced real `after_reject:...`
    # phenomenon keys for sessions that were genuinely `before`. Reading
    # the job's own real field directly fixes both the live path and the
    # lab path identically (lab's own query-string value and this field
    # already agree, by construction of the same `sub_payload`).
    consent_state = job.stage_params.get("consent_state")
    if not consent_state:
        query = urlsplit(job.target_url).query
        consent_state = "before" if "before" in query else "after_reject"
    repetition_no = job.stage_params.get("repetition_no") or 1
    fp_key_scope = FpKeyScope(bytes.fromhex(job.fp_key_hex))
    try:
        session = run_browser_session(
            job.target_url,
            flow=consent_state,
            authorization=authorization,
            fp_key_scope=fp_key_scope,
            lab_resolver=lab_resolver,
        )
    finally:
        fp_key_scope.destroy()

    return build_capture_bundle(
        session,
        job_id=job.job_id,
        # Not read back server-side (`tibyan.agent_api.stage_hooks.
        # on_job_completed` uses its own server-side `ops.jobs` row
        # instead) — same disclosed cosmetic placeholder
        # `test_b24_browser_capture_pipeline_e2e.py` already uses.
        audit_id="not-read-by-the-server",
        node_id=identity.key_id,
        scan_profile_id=job.scan_profile_id,
        session_id=str(uuid.uuid4()),
        consent_state=consent_state,
        repetition_no=int(repetition_no),
        started_at=datetime.now(UTC),
        identity=identity,
    )


def _run_one_job(
    client: AgentV1Client,
    job: JobClaimResponse,
    *,
    identity: NodeIdentity,
    lab_resolver: LabResolver | None,
) -> None:
    authorization = TargetAuthorization(
        origin_etld1=job.authorization.origin_etld1,
        allow_discovered_third_parties=job.authorization.allow_discovered_third_parties,
    )
    print(f"job claimed: job_id={job.job_id} stage={job.stage}", flush=True)
    with _JobHeartbeat(client, job.job_id):
        try:
            if job.stage == "fetch_policy":
                bundle = _run_fetch_policy(
                    job, authorization=authorization, lab_resolver=lab_resolver
                )
                bundle_sha256_hex = "not-checked-this-phase"
            elif job.stage == "run_sessions":
                bundle = _run_sessions_job(
                    job, authorization=authorization, lab_resolver=lab_resolver, identity=identity
                )
                bundle_sha256_hex = str(bundle.get("bundle_sha256", "not-checked"))
            else:
                client.fail_job(job.job_id, FailJobRequest(code="agent_error"))
                print(
                    f"job failed: job_id={job.job_id} code=agent_error (unknown stage)",
                    flush=True,
                )
                return
        except Exception as exc:  # noqa: BLE001 - must fail with a closed code, never swallow (B28)
            code = _map_exception_to_fail_code(exc)
            # The agent_api call itself may also be down — a failed fail()
            # must never crash the scanner loop either.
            with contextlib.suppress(Exception):
                client.fail_job(job.job_id, FailJobRequest(code=code))
            print(f"job failed: job_id={job.job_id} stage={job.stage} code={code}", flush=True)
            return
    try:
        client.complete_job(
            job.job_id, CompleteJobRequest(bundle=bundle, bundle_sha256_hex=bundle_sha256_hex)
        )
    except Exception as exc:  # noqa: BLE001 - must never crash the scanner loop (B33 scanner-fix)
        # Real, observed failure mode: `complete_job` (already retried with
        # backoff over fresh connections, see `AgentV1Client.complete_job`)
        # can still exhaust its retries for real (e.g. the API is genuinely
        # down). Previously this propagated out of `_run_one_job` entirely,
        # taking down `_loop`/`main` with it -- the whole scanner process
        # exited ("تبيان_سكانر: توقّف.") and the job was left locked
        # ('running') with nobody left to ever retry or fail it: a real
        # audit stuck "queued" forever with no explicit failure recorded
        # anywhere. A job must NEVER be left silently stuck -- if we cannot
        # report success, we must explicitly report failure (the agent_api
        # call itself may also be unreachable, so this best-effort `fail_job`
        # must never raise either; worst case the lease-expiry reaper still
        # recovers this job for a future attempt).
        code = _map_exception_to_fail_code(exc)
        with contextlib.suppress(Exception):
            client.fail_job(job.job_id, FailJobRequest(code=code))
        print(
            f"job failed: job_id={job.job_id} stage={job.stage} code={code} "
            f"(complete_job exhausted retries: {exc})",
            flush=True,
        )
        return
    print(f"job completed: job_id={job.job_id} stage={job.stage}", flush=True)


def _loop(client: AgentV1Client, *, identity: NodeIdentity, pools: tuple[str, ...]) -> None:
    lab_resolver = _build_lab_resolver()
    poll_seconds = float(os.environ.get("TIBYAN_SCANNER_POLL_SECONDS", str(DEFAULT_POLL_SECONDS)))
    while not _STOP.is_set():
        try:
            job = client.claim_job(JobClaimRequest(queue="capture", pools=pools))
        except (AgentProtocolError, OSError) as exc:
            # VERDICT-POWER-6 item A2(a) -- the real, proven cause of every
            # live audit hanging forever at fetch_policy/run_sessions: a
            # raw socket error from the underlying HTTP client (confirmed
            # live: `TimeoutError: timed out` from `http.client`'s
            # `getresponse()`, a subclass of `OSError`, not of
            # `AgentProtocolError`) was never caught here, so it propagated
            # out of this loop and exited the entire scanner process with
            # nobody left to ever claim a `queue='capture'` job again. A
            # transient network blip talking to agent_api must be survived
            # the same way the worker already survives a transient DB blip
            # (`tibyan.worker.__main__`'s own backoff) -- retried on the
            # next poll, never a process exit.
            print(f"claim_job failed: {exc}", flush=True)
            _STOP.wait(poll_seconds)
            continue
        if job is None:
            _STOP.wait(poll_seconds)
            continue
        _run_one_job(client, job, identity=identity, lab_resolver=lab_resolver)


def main() -> None:
    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    key_file = os.environ.get("TIBYAN_NODE_KEY_FILE", DEFAULT_KEY_FILE)
    try:
        identity = load_node_identity(key_file)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc

    base_url = os.environ.get("TIBYAN_AGENT_API_BASE_URL")
    if not base_url:
        host = os.environ.get("TIBYAN_AGENT_API_HOST", DEFAULT_AGENT_API_HOST)
        port = os.environ.get("TIBYAN_AGENT_API_PORT", DEFAULT_AGENT_API_PORT)
        base_url = f"http://{host}:{port}"
    pools = tuple(
        p.strip() for p in os.environ.get("TIBYAN_SCANNER_POOLS", "sa").split(",") if p.strip()
    )

    client = AgentV1Client(base_url, identity)
    print(
        f"tibyan_scanner: key_id={identity.key_id} base_url={base_url} pools={pools}", flush=True
    )
    # VERDICT-POWER-6 item A2(a): defense in depth on top of the narrower
    # fix inside `_loop` itself -- an uncaught exception of ANY kind here
    # must never exit this process while a clean SIGINT/SIGTERM (`_STOP`)
    # has not been requested, since nothing else claims `queue='capture'`
    # jobs. Capped backoff mirrors `tibyan.worker.__main__`'s own pattern.
    backoff = 1.0
    try:
        while not _STOP.is_set():
            try:
                _loop(client, identity=identity, pools=pools)
                break  # _loop only returns normally once _STOP is set
            except Exception as exc:  # noqa: BLE001 - never die silently, never die at all
                print(f"tibyan_scanner: unexpected error, restarting loop: {exc}", flush=True)
                _STOP.wait(backoff)
                backoff = min(backoff * 2, 30.0)
    finally:
        print("tibyan_scanner: توقّف.", flush=True)


if __name__ == "__main__":
    main()
