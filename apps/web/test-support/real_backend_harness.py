"""Standalone real-backend process for `apps/web`'s own end-to-end test
(`src/__tests__/real-backend.e2e.test.ts`). Lives under `apps/web/` (the
frontend's own test support), NOT under `apps/api/` — it imports and
drives B9's real, already-built modules read-only; it does not add to or
modify any backend file, so the backend regression suite this phase also
runs stays the proof that nothing here touched production code.

It is, deliberately, almost the exact same orchestration
`apps/api/tests/db/test_public_api_e2e.py` already proved once (lab site
HTTP server + `agent_api` + the real B8 pipeline draining + the real
`public_api`/SSE surface) — reused rather than reinvented, except this
version keeps running as a long-lived process instead of asserting once
and exiting, so a separate (Node/Vitest) client can drive the REAL React
pages against it for real HTTP/SSE requests of its own choosing.

Protocol with the parent (Node) process:
  stdout, exactly one line when ready:
    "READY " + json.dumps({"port": <int>, "etld1": str, "site_url": str,
                            "policy_url": str, "claim": {...}})
  or, if no real PostgreSQL is available in this sandbox (neither Docker
  nor TIBYAN_TEST_DATABASE_URL — the exact same disclosed-skip condition
  `apps/api/tests/db/conftest.py` already uses):
    "SKIP " + <reason>
  then exits 0 immediately (never falls back to a fake/mocked server).

  stdin: a background thread keeps draining the real pipeline queue every
  ~0.3s for as long as the process lives. The main thread blocks reading
  stdin lines; a line equal to "STOP" (or EOF) ends the loop and lets the
  real `with`-managed resources (Testcontainers Postgres, if used) shut
  down through normal Python control flow — no OS signal handling relied
  upon, so this works identically on Windows and POSIX.
"""

from __future__ import annotations

import contextlib
import http.server
import json
import os
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

REPO_ROOT = Path(__file__).resolve().parents[3]
API_ROOT = REPO_ROOT / "apps" / "api"


def _docker_available() -> bool:
    try:
        result = subprocess.run(["docker", "info"], capture_output=True, timeout=20, check=False)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0


def _acquire_dsn() -> str | None:
    external = os.environ.get("TIBYAN_TEST_DATABASE_URL")
    if external:
        return external
    if not _docker_available():
        return None
    from testcontainers.postgres import PostgresContainer

    container = PostgresContainer(
        "postgres:16", username="tibyan", password="tibyan_test", dbname="tibyan"
    )
    container.start()
    # Same D-ENG-B4-8 fix the backend's own conftest.py needs: force
    # 127.0.0.1 — `localhost` was observed to hang 20+ minutes in this
    # exact sandbox (Windows + WSL2 + Docker Desktop DNS ordering).
    url = container.get_connection_url().replace("postgresql+psycopg2://", "postgresql://")
    url = url.replace("@localhost:", "@127.0.0.1:")
    _ACTIVE_CONTAINERS.append(container)
    return url


_ACTIVE_CONTAINERS: list[object] = []


def _migrate(dsn: str) -> None:
    env = {**os.environ, "TIBYAN_MIGRATE_DATABASE_URL": dsn, "PYTHONUTF8": "1"}
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", "upgrade", "head"],
        cwd=API_ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"alembic upgrade head failed:\n{result.stdout}\n{result.stderr}")


def main() -> int:
    dsn = _acquire_dsn()
    if dsn is None:
        print(
            "SKIP no real PostgreSQL available (neither Docker nor TIBYAN_TEST_DATABASE_URL)",
            flush=True,
        )
        return 0

    os.environ["TIBYAN_LAB_MODE_ENABLED"] = "1"
    _migrate(dsn)

    # Imports deferred until after env/migration setup, same ordering
    # reason `test_public_api_e2e.py` itself follows (TIBYAN_LAB_MODE_ENABLED
    # must be set before any module reads it at import time, if ever).
    import psycopg

    from tibyan.agent_api.nodes import register_node
    from tibyan.agent_api.server import make_agent_api_server
    from tibyan.agent_api.server import run_in_background as run_agent_in_background
    from tibyan.public_api.app import create_app
    from tibyan.public_api.server import run_in_background as run_public_in_background
    from tibyan.worker.runner import drain_pipeline_queue
    from tibyan_common.etld1 import etld1
    from tibyan_common.signing import generate_node_identity
    from tibyan_lab.generator import render_index_html_for_consent_state, render_policy_html
    from tibyan_lab.scenarios.s1_honors_reject import CLAIM
    from tibyan_lab.scenarios.s1_honors_reject import SCENARIO as S1_SCENARIO
    from tibyan_scanner.authorization import TargetAuthorization
    from tibyan_scanner.capture.session import run_session
    from tibyan_scanner.fetch_gate import guarded_fetch
    from tibyan_scanner.protocol.client import AgentV1Client
    from tibyan_scanner.protocol.models import CompleteJobRequest, FailJobRequest, JobClaimRequest

    tracker_host = "ads.lab"
    lab_env = {"TIBYAN_LAB_MODE_ENABLED": "1"}
    main_host = f"b10-web-{uuid.uuid4().hex[:10]}.lab"
    policy_html = render_policy_html(S1_SCENARIO).encode("utf-8")

    class LabHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            host = (self.headers.get("Host") or "").split(":")[0]
            if host == tracker_host:
                self.send_response(200)
                self.send_header("Content-Type", "image/gif")
                self.end_headers()
                self.wfile.write(b"GIF89a-synthetic-pixel")
                return
            if host == main_host and self.path.startswith("/privacy-policy"):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(policy_html)
                return
            if host == main_host:
                query = parse_qs(urlsplit(self.path).query)
                consent_state = query.get("consent", ["before"])[0]
                body = render_index_html_for_consent_state(S1_SCENARIO, consent_state).encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_response(404)
            self.end_headers()

        def log_message(self, *_args: object) -> None:
            pass

    lab_server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), LabHandler)
    lab_thread = threading.Thread(target=lab_server.serve_forever, daemon=True)
    lab_thread.start()
    lab_port = lab_server.server_port

    agent_server = make_agent_api_server(dsn, port=0)
    run_agent_in_background(agent_server)

    identity = generate_node_identity(f"b10-web-node-{uuid.uuid4().hex[:8]}")
    with psycopg.connect(dsn, autocommit=True) as conn:
        register_node(
            conn,
            name=f"b10-web-scanner-{uuid.uuid4().hex[:8]}",
            key_id=identity.key_id,
            public_key_bytes=identity.public_key_bytes,
        )

    app = create_app(dsn)
    public_server, public_thread, public_port = run_public_in_background(app)

    client = AgentV1Client(f"http://127.0.0.1:{agent_server.server_port}", identity)
    lab_resolver = lambda _host: ("127.0.0.1", lab_port)  # noqa: E731
    stop_draining = threading.Event()

    def _drain_forever() -> None:
        while not stop_draining.is_set():
            did_work = False
            for _ in range(20):
                job = client.claim_job(JobClaimRequest(queue="capture", pools=("sa",)))
                if job is None:
                    break
                did_work = True
                authorization = TargetAuthorization(
                    origin_etld1=job.authorization.origin_etld1,
                    allow_discovered_third_parties=job.authorization.allow_discovered_third_parties,
                )
                try:
                    if job.stage == "fetch_policy":
                        result = guarded_fetch(
                            job.target_url,
                            authorization=authorization,
                            lab_resolver=lab_resolver,
                            env=lab_env,
                        )
                        bundle = {
                            "text_original": result.body.decode("utf-8"),
                            "http_status": result.status,
                        }
                    elif job.stage == "run_sessions":
                        flow = urlsplit(job.target_url).query
                        session = run_session(
                            job.target_url,
                            flow="before" if "before" in flow else "after_reject",
                            authorization=authorization,
                            lab_resolver=lab_resolver,
                            env=lab_env,
                        )
                        matches_recipient = any(
                            r.target_etld1 == etld1(tracker_host) and r.status == 200
                            for r in session.requests
                        )
                        bundle = {
                            "matches_recipient": matches_recipient,
                            "tracker_host": tracker_host,
                            "tracker_etld1": etld1(tracker_host),
                        }
                    else:
                        client.fail_job(job.job_id, FailJobRequest(code="agent_error"))
                        continue
                    client.complete_job(
                        job.job_id,
                        CompleteJobRequest(
                            bundle=bundle, bundle_sha256_hex="not-checked-this-phase"
                        ),
                    )
                except Exception:  # noqa: BLE001 — a malformed/orphaned job must not kill this loop
                    client.fail_job(job.job_id, FailJobRequest(code="agent_error"))
            pipeline_stages = drain_pipeline_queue(dsn)
            if pipeline_stages:
                did_work = True
            if not did_work:
                time.sleep(0.3)

    drain_thread = threading.Thread(target=_drain_forever, daemon=True)
    drain_thread.start()

    ready = {
        "port": public_port,
        "etld1": etld1(main_host),
        "site_url": f"http://{main_host}/",
        "policy_url": f"http://{main_host}/privacy-policy.html",
        "claim": {
            "quote_text": CLAIM.quote_text_ar,
            "predicate_id": CLAIM.predicate_id,
            "polarity": CLAIM.polarity,
            "modality": CLAIM.modality,
            "condition_type": CLAIM.condition_type,
            "actions": list(CLAIM.actions),
            "data_categories": list(CLAIM.data_categories),
        },
    }
    print("READY " + json.dumps(ready), flush=True)

    for line in sys.stdin:
        if line.strip() == "STOP":
            break

    stop_draining.set()
    agent_server.shutdown()
    lab_server.shutdown()
    public_server.should_exit = True
    public_thread.join(timeout=5.0)
    for container in _ACTIVE_CONTAINERS:
        with contextlib.suppress(Exception):
            container.stop()  # type: ignore[attr-defined]
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
