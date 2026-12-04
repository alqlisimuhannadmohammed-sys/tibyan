"""B32a Part C -- the real browser proof: drives the REAL separate-process
stack (API + worker + agent_api + scanner, real PostgreSQL, real lab-site
HTTP/HTTPS servers) through the REAL React web UI with Playwright, for
scenarios A and B, plus one blocked (unauthorized-domain) case. Saves
screenshots under doc/phases/B32a-evidence/.

Deliberately a standalone script, not a pytest test: it needs to run a
real `vite` dev server + a real Playwright browser alongside the Python
process stack, which is awkward to express as a single pytest fixture
graph. The process-stack/lab-site helpers below are a disclosed,
deliberate duplication of `apps/api/tests/db/
test_b30_scenarios_ab_live_process_e2e.py`'s own private helpers (same
project precedent as that file's own docstrings for other duplications) --
trimmed to only what this proof needs (no Groq-gate specifics, no DB
assertions; the DB-level proof already exists in that test file).

Run with (repo root, real Docker + a real Groq key in the environment):
    PYTHONUTF8=1 python -m uv run python apps/web/test-support/playwright_live_proof.py

Never run in CI -- this starts a real browser, real local servers, and
spends a real LLM key, matching this project's `live_llm`/Playwright-gated
test discipline elsewhere.
"""

from __future__ import annotations

import contextlib
import datetime
import json
import os
import secrets
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any

import httpx
import psycopg
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

REPO_ROOT = Path(__file__).resolve().parents[3]
API_ROOT = REPO_ROOT / "apps" / "api"
SCANNER_ROOT = REPO_ROOT / "apps" / "scanner"
WEB_ROOT = REPO_ROOT / "apps" / "web"
REGISTER_TOOL = REPO_ROOT / "tools" / "register_scan_node.py"
EVIDENCE_DIR = REPO_ROOT / "doc" / "phases" / "B32a-evidence"

_TOOLS_DIR = REPO_ROOT / "tools"
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
from authorize_domain import authorize_domain  # noqa: E402

from tibyan_lab.generator import (  # noqa: E402
    render_index_html_for_consent_state,
    render_policy_html,
)
from tibyan_lab.scenario import ExpectedOutcome, LabClaim, Scenario  # noqa: E402
from tibyan_lab.site_config import SiteConfig  # noqa: E402

CLAIM_TEXT = "لا نشارك أي معرّف كوكي مع أي طرف ثالث إطلاقاً."


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _spawn(
    cmd: list[str], *, cwd: Path, env: dict[str, str], log_path: Path
) -> tuple[subprocess.Popen[bytes], object]:
    log_file = log_path.open("w", encoding="utf-8", errors="replace")
    proc = subprocess.Popen(cmd, cwd=str(cwd), env=env, stdout=log_file, stderr=subprocess.STDOUT)
    return proc, log_file


def _terminate(proc: subprocess.Popen[bytes]) -> None:
    if proc.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    else:
        proc.terminate()
    with contextlib.suppress(subprocess.TimeoutExpired):
        proc.wait(timeout=10)


def _wait_http_reachable(url: str, *, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    last_exc: Exception | None = None
    while time.monotonic() < deadline:
        try:
            httpx.get(url, timeout=2.0)
            return
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            time.sleep(0.3)
    raise RuntimeError(f"{url} never became reachable: {last_exc}")


def _acquire_dsn() -> str:
    external = os.environ.get("TIBYAN_TEST_DATABASE_URL")
    if external:
        return external
    from testcontainers.postgres import PostgresContainer

    container = PostgresContainer(
        "postgres:16", username="tibyan", password="tibyan_test", dbname="tibyan_b32a_proof"
    )
    container.start()
    _ACTIVE_CONTAINERS.append(container)
    url = container.get_connection_url().replace("postgresql+psycopg2://", "postgresql://")
    return url.replace("@localhost:", "@127.0.0.1:")


_ACTIVE_CONTAINERS: list[Any] = []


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


def _base_env(dsn: str) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONUNBUFFERED"] = "1"
    env["DATABASE_URL"] = dsn
    env["TIBYAN_LLM_EXTRACTION_ENABLED"] = "1"
    env["TIBYAN_LLM_GATE_ENABLED"] = "1"
    env["AI_PROVIDER_PRIMARY"] = "groq"
    env["TIBYAN_LAB_MODE_ENABLED"] = "1"
    return env


def _build_process_stack(dsn: str, env: dict[str, str], *, prefix: str) -> dict[str, object]:
    log_dir = Path(tempfile.mkdtemp(prefix=prefix))
    api_port = _free_port()
    agent_api_port = _free_port()
    env["TIBYAN_API_HOST"] = "127.0.0.1"
    env["TIBYAN_API_PORT"] = str(api_port)
    env["TIBYAN_AGENT_API_HOST"] = "127.0.0.1"
    env["TIBYAN_AGENT_API_PORT"] = str(agent_api_port)

    node_key_file = log_dir / "scanner-node.key"
    register_env = dict(env)
    register_env["TIBYAN_NODE_KEY_FILE"] = str(node_key_file)
    register_env["TIBYAN_NODE_NAME"] = f"{prefix}-node-{uuid.uuid4().hex[:8]}"
    result = subprocess.run(
        [sys.executable, str(REGISTER_TOOL)],
        cwd=str(REPO_ROOT),
        env=register_env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if result.returncode != 0:
        raise RuntimeError(f"register_scan_node.py failed:\n{result.stdout}\n{result.stderr}")

    procs = [
        _spawn(
            [sys.executable, "-m", "tibyan"],
            cwd=API_ROOT,
            env=env,
            log_path=log_dir / "api.log",
        ),
        _spawn(
            [sys.executable, "-m", "tibyan.worker"],
            cwd=API_ROOT,
            env=env,
            log_path=log_dir / "worker.log",
        ),
        _spawn(
            [sys.executable, "-m", "tibyan.agent_api"],
            cwd=API_ROOT,
            env=env,
            log_path=log_dir / "agent_api.log",
        ),
    ]
    api_base = f"http://127.0.0.1:{api_port}"
    agent_api_base = f"http://127.0.0.1:{agent_api_port}"
    _wait_http_reachable(f"{api_base}/healthz", timeout=60.0)
    _wait_http_reachable(f"{agent_api_base}/egress-echo", timeout=30.0)
    return {
        "dsn": dsn,
        "api_base": api_base,
        "env": env,
        "log_dir": log_dir,
        "node_key_file": node_key_file,
        "procs": procs,
    }


def _teardown_process_stack(stack: dict[str, object]) -> None:
    for proc, log in stack["procs"]:
        _terminate(proc)
        log.close()


def _start_scanner(
    stack: dict[str, object], *, name: str, lab_port: int, host_port_map: dict[str, int]
) -> tuple[subprocess.Popen[bytes], object]:
    env = dict(stack["env"])
    env["TIBYAN_NODE_KEY_FILE"] = str(stack["node_key_file"])
    env["TIBYAN_SCANNER_POLL_SECONDS"] = "0.5"
    env["TIBYAN_LAB_HTTP_HOST"] = "127.0.0.1"
    env["TIBYAN_LAB_HTTP_PORT"] = str(lab_port)
    env["TIBYAN_LAB_HOST_PORT_MAP"] = json.dumps(host_port_map)
    log_path = stack["log_dir"] / f"scanner-{name}.log"
    return _spawn(
        [sys.executable, "-m", "tibyan_scanner"], cwd=SCANNER_ROOT, env=env, log_path=log_path
    )


def _generate_self_signed_cert(hostnames: list[str], out_dir: Path) -> tuple[Path, Path]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, hostnames[0])])
    now = datetime.datetime.now(datetime.UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=2))
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName(h) for h in hostnames]), critical=False
        )
        .sign(key, hashes.SHA256())
    )
    keyfile = out_dir / "tracker-key.pem"
    certfile = out_dir / "tracker-cert.pem"
    keyfile.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    certfile.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return certfile, keyfile


def _lab_scenario(*, scenario_id: str, title_ar: str, site_config: SiteConfig) -> Scenario:
    claim = LabClaim(
        claim_id=f"{scenario_id}-claim",
        quote_text_ar=CLAIM_TEXT,
        predicate_id="P.NO_ID_TO_RECIPIENT",
        polarity="negative",
        modality="COMMITMENT",
        condition_type="NONE",
        actions=("SHARE",),
        data_categories=("ID.COOKIE",),
        recipient_type="THIRD_PARTY_GENERIC",
    )
    return Scenario(
        scenario_id=scenario_id,
        title_ar=title_ar,
        description_ar="B32a Part C live browser proof -- real E1, no fixture claim.",
        site_config=site_config,
        claims=(claim,),
        build_facts=lambda: {},
        expected={claim.claim_id: ExpectedOutcome(kind="verdict", verdict="consistent")},
    )


def _make_main_server(
    scenario: Scenario, *, main_host: str, tracker_host: str | None = None
) -> object:
    import http.server

    index_html_text = render_index_html_for_consent_state(scenario, "before")
    if tracker_host is not None:
        index_html_text = index_html_text.replace(f"http://{tracker_host}", f"https://{tracker_host}")
    index_html = index_html_text.encode("utf-8")
    policy_html = render_policy_html(scenario).encode("utf-8")

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            host = (self.headers.get("Host") or "").split(":")[0]
            if host == main_host and self.path.startswith("/privacy-policy"):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(policy_html)))
                self.end_headers()
                self.wfile.write(policy_html)
                return
            if host == main_host:
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(index_html)))
                self.end_headers()
                self.wfile.write(index_html)
                return
            self.send_response(404)
            self.end_headers()

        def log_message(self, *_args: object) -> None:
            pass

    return http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)


def _make_tracker_server(tracker_host: str, *, cert_dir: Path) -> object:
    import http.server

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            token = secrets.token_hex(16)
            self.send_response(200)
            self.send_header("Content-Type", "image/gif")
            self.send_header("Set-Cookie", f"trk={token}; Path=/; SameSite=None; Secure")
            body = b"GIF89a-b32a-synthetic"
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args: object) -> None:
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    certfile, keyfile = _generate_self_signed_cert([tracker_host], cert_dir)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(certfile=str(certfile), keyfile=str(keyfile))
    server.socket = ctx.wrap_socket(server.socket, server_side=True)
    return server


def _start_vite(api_base: str) -> tuple[subprocess.Popen[bytes], object, int]:
    port = _free_port()
    env = dict(os.environ)
    env["TIBYAN_API_PROXY_TARGET"] = api_base
    log_dir = Path(tempfile.mkdtemp(prefix="tibyan-b32a-web-"))
    npx = "npx.cmd" if sys.platform == "win32" else "npx"
    proc, log = _spawn(
        [npx, "vite", "--port", str(port), "--strictPort"],
        cwd=WEB_ROOT,
        env=env,
        log_path=log_dir / "vite.log",
    )
    _wait_http_reachable(f"http://127.0.0.1:{port}/", timeout=60.0)
    return proc, log, port


def run_scenario(
    *, scenario_id: str, with_tracker: bool, page: Any, web_base: str, stack: dict[str, object]
) -> None:
    main_host = f"b32a-{scenario_id}-{uuid.uuid4().hex[:10]}.lab"
    tracker_host = f"b32a-tracker-{uuid.uuid4().hex[:10]}.lab" if with_tracker else None
    site_config = SiteConfig(
        site_id=scenario_id,
        fires_pixel_before_consent=tracker_host is not None,
        honors_reject=True,
        third_party_domains=(tracker_host,) if tracker_host else (),
        title_ar=f"B32a Part C -- {scenario_id}",
    )
    scenario = _lab_scenario(
        scenario_id=scenario_id, title_ar=site_config.title_ar, site_config=site_config
    )
    main_server = _make_main_server(scenario, main_host=main_host, tracker_host=tracker_host)
    threading.Thread(target=main_server.serve_forever, daemon=True).start()
    main_port = main_server.server_port
    host_port_map = {main_host: main_port}

    tracker_server = None
    cert_tmpdir: Path | None = None
    if tracker_host is not None:
        cert_tmpdir = Path(tempfile.mkdtemp(prefix="tibyan-b32a-cert-"))
        tracker_server = _make_tracker_server(tracker_host, cert_dir=cert_tmpdir)
        threading.Thread(target=tracker_server.serve_forever, daemon=True).start()
        host_port_map[tracker_host] = tracker_server.server_port

    scanner_proc, scanner_log = _start_scanner(
        stack, name=scenario_id, lab_port=main_port, host_port_map=host_port_map
    )
    try:
        with psycopg.connect(stack["dsn"], autocommit=True) as conn:
            authorize_domain(
                conn,
                domain=main_host,
                basis="owner_request: B32a Part C browser proof",
                authorized_by="operator:b32a-proof",
                expires_at=None,
                update=False,
            )

        page.goto(web_base)
        page.get_by_label("عنوان الموقع المراد فحصه").fill(f"http://{main_host}/")
        page.get_by_role("checkbox").check()
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(EVIDENCE_DIR / f"{scenario_id}-1-form.png"), full_page=True)
        page.get_by_role("button", name="ابدأ الفحص").click()

        page.wait_for_selector("text=سير الفحص الحيّ", timeout=15_000)
        page.wait_for_timeout(2_000)
        page.screenshot(path=str(EVIDENCE_DIR / f"{scenario_id}-2-progress.png"), full_page=True)

        page.wait_for_selector("text=عرض التقرير", timeout=240_000)
        page.screenshot(path=str(EVIDENCE_DIR / f"{scenario_id}-3-outcome.png"), full_page=True)
        page.get_by_role("button", name="عرض التقرير").click()

        page.wait_for_selector("text=تقرير التدقيق", timeout=15_000)
        page.wait_for_selector("text=ملخّص سلسلة التجزئة", timeout=60_000)
        page.wait_for_timeout(1_000)
        page.screenshot(path=str(EVIDENCE_DIR / f"{scenario_id}-4-report.png"), full_page=True)
        print(f"[{scenario_id}] screenshots saved under {EVIDENCE_DIR}")
    finally:
        _terminate(scanner_proc)
        scanner_log.close()
        main_server.shutdown()
        if tracker_server is not None:
            tracker_server.shutdown()


def run_blocked_case(*, page: Any, web_base: str) -> None:
    page.goto(web_base)
    page.get_by_label("عنوان الموقع المراد فحصه").fill("http://169.254.169.254/")
    page.get_by_role("checkbox").check()
    page.get_by_role("button", name="ابدأ الفحص").click()
    page.wait_for_selector("[role=alert]", timeout=15_000)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(EVIDENCE_DIR / "blocked-case-rejection.png"), full_page=True)
    print(f"[blocked-case] screenshot saved under {EVIDENCE_DIR}")


def main() -> int:
    if not os.environ.get("GROQ_API_KEY"):
        from tibyan.adapters.llm.env_loading import load_dotenv_into_environ  # noqa: PLC0415

        load_dotenv_into_environ(REPO_ROOT / ".env.local")
        load_dotenv_into_environ(REPO_ROOT / ".env")
    if not os.environ.get("GROQ_API_KEY"):
        print("GROQ_API_KEY not set -- cannot run the real live browser proof", file=sys.stderr)
        return 1

    from playwright.sync_api import sync_playwright

    dsn = _acquire_dsn()
    try:
        _migrate(dsn)
        stack = _build_process_stack(dsn, _base_env(dsn), prefix="tibyan-b32a-proof")
        try:
            vite_proc, vite_log, vite_port = _start_vite(stack["api_base"])
            web_base = f"http://127.0.0.1:{vite_port}"
            try:
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(headless=True)
                    context = browser.new_context(locale="ar")
                    page = context.new_page()

                    run_scenario(
                        scenario_id="scenario-a",
                        with_tracker=False,
                        page=page,
                        web_base=web_base,
                        stack=stack,
                    )
                    run_scenario(
                        scenario_id="scenario-b",
                        with_tracker=True,
                        page=page,
                        web_base=web_base,
                        stack=stack,
                    )
                    run_blocked_case(page=page, web_base=web_base)

                    browser.close()
            finally:
                _terminate(vite_proc)
                vite_log.close()
        finally:
            _teardown_process_stack(stack)
    finally:
        for container in _ACTIVE_CONTAINERS:
            with contextlib.suppress(Exception):
                container.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
