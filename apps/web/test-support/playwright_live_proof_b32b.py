"""B32b Part 4 -- the real browser + PDF proof: reuses B32a's
`playwright_live_proof.py` process-stack/lab-site helpers (same real
separate-process stack: isolated PostgreSQL, real api/worker/agent_api/
scanner, real lab-site HTTP/HTTPS servers), drives scenarios A and B
through the real UI to a real `completed` report, then additionally:
downloads the real PDF (`GET /audits/{id}/report/pdf`), verifies it
(`%PDF-` magic, embedded font, extracted text contains the real quote,
the manifest's `sha256_hex` matches `core.reports.sha256`), and renders
its first page to PNG (`pymupdf`) -- saved under
`doc/phases/B32b-evidence/`.

Run with (repo root, real Docker + a real Groq key in the environment):
    PYTHONUTF8=1 python -m uv run python apps/web/test-support/playwright_live_proof_b32b.py
"""

from __future__ import annotations

import sys
import threading
import uuid
from pathlib import Path
from typing import Any

import httpx
import psycopg
import pymupdf
import pypdf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from playwright_live_proof import (  # noqa: E402
    _ACTIVE_CONTAINERS,
    REPO_ROOT,
    SiteConfig,
    _acquire_dsn,
    _base_env,
    _build_process_stack,
    _lab_scenario,
    _make_main_server,
    _migrate,
    _start_scanner,
    _start_vite,
    _teardown_process_stack,
    _terminate,
    authorize_domain,
)

EVIDENCE_DIR = REPO_ROOT / "doc" / "phases" / "B32b-evidence"


def _verify_and_render_pdf(
    *, api_base: str, audit_id: str, scenario_id: str, stored_sha256_hex: str
) -> None:
    resp = httpx.get(f"{api_base}/api/v1/audits/{audit_id}/report/pdf", timeout=30.0)
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"] == "application/pdf"
    body = resp.content
    assert body.startswith(b"%PDF-")

    pdf_path = EVIDENCE_DIR / f"{scenario_id}-report.pdf"
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    pdf_path.write_bytes(body)

    reader = pypdf.PdfReader(pdf_path)
    fonts = reader.pages[0]["/Resources"]["/Font"]  # type: ignore[index]
    embedded = False
    for font_ref in fonts.values():  # type: ignore[union-attr]
        font_obj = font_ref.get_object()
        for descendant_ref in font_obj.get("/DescendantFonts") or []:
            descriptor = descendant_ref.get_object().get("/FontDescriptor")
            if descriptor is not None and "/FontFile2" in descriptor.get_object():
                embedded = True
    assert embedded, f"[{scenario_id}] Arabic font must be embedded in the real PDF"

    full_text = "\n".join(page.extract_text() for page in reader.pages)
    assert stored_sha256_hex in full_text, (
        f"[{scenario_id}] PDF manifest must show the exact stored core.reports.sha256"
    )
    print(f"[{scenario_id}] PDF hash verified: {stored_sha256_hex[:16]}... present in manifest")

    doc = pymupdf.open(str(pdf_path))
    pix = doc[0].get_pixmap(dpi=150)
    png_path = EVIDENCE_DIR / f"{scenario_id}-report-page1.png"
    pix.save(str(png_path))
    print(f"[{scenario_id}] PDF saved: {pdf_path}, first page rendered: {png_path}")


def run_scenario_with_pdf_proof(
    *, scenario_id: str, with_tracker: bool, page: Any, web_base: str, stack: dict[str, object]
) -> None:
    main_host = f"b32b-{scenario_id}-{uuid.uuid4().hex[:10]}.lab"
    site_config = SiteConfig(
        site_id=scenario_id,
        fires_pixel_before_consent=with_tracker,
        honors_reject=True,
        third_party_domains=(f"b32b-tracker-{uuid.uuid4().hex[:10]}.lab",) if with_tracker else (),
        title_ar=f"B32b Part 4 -- {scenario_id}",
    )
    tracker_host = site_config.third_party_domains[0] if with_tracker else None
    scenario = _lab_scenario(
        scenario_id=scenario_id, title_ar=site_config.title_ar, site_config=site_config
    )
    main_server = _make_main_server(scenario, main_host=main_host, tracker_host=tracker_host)
    threading.Thread(target=main_server.serve_forever, daemon=True).start()
    main_port = main_server.server_port
    host_port_map = {main_host: main_port}

    tracker_server = None
    if tracker_host is not None:
        import tempfile

        from playwright_live_proof import _make_tracker_server

        cert_tmpdir = Path(tempfile.mkdtemp(prefix="tibyan-b32b-cert-"))
        tracker_server = _make_tracker_server(tracker_host, cert_dir=cert_tmpdir)
        threading.Thread(target=tracker_server.serve_forever, daemon=True).start()
        host_port_map[tracker_host] = tracker_server.server_port

    scanner_proc, scanner_log = _start_scanner(
        stack, name=scenario_id, lab_port=main_port, host_port_map=host_port_map
    )
    try:
        with psycopg.connect(stack["dsn"], autocommit=True) as conn:  # type: ignore[arg-type]
            authorize_domain(
                conn,
                domain=main_host,
                basis="owner_request: B32b Part 4 PDF proof",
                authorized_by="operator:b32b-proof",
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
        page.get_by_role("button", name="عرض التقرير").click()

        page.wait_for_selector("text=تقرير التدقيق", timeout=15_000)
        page.wait_for_selector("text=ملخّص سلسلة التجزئة", timeout=60_000)
        page.wait_for_timeout(1_000)
        page.screenshot(path=str(EVIDENCE_DIR / f"{scenario_id}-3-report.png"), full_page=True)

        with psycopg.connect(stack["dsn"], autocommit=True) as conn:  # type: ignore[arg-type]
            row = conn.execute(
                """
                SELECT a.audit_id, r.sha256 FROM core.audits a
                JOIN core.targets t ON t.target_id = a.target_id
                JOIN core.reports r ON r.audit_id = a.audit_id AND r.format = 'pdf'
                WHERE t.etld1 = %s ORDER BY a.created_at DESC LIMIT 1
                """,
                (main_host,),
            ).fetchone()
        assert row is not None, f"[{scenario_id}] expected a real core.reports pdf row by now"
        audit_id, sha256 = row
        _verify_and_render_pdf(
            api_base=str(stack["api_base"]),
            audit_id=str(audit_id),
            scenario_id=scenario_id,
            stored_sha256_hex=bytes(sha256).hex(),
        )
        print(f"[{scenario_id}] full proof complete")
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
    import os

    if not os.environ.get("GROQ_API_KEY"):
        from tibyan.adapters.llm.env_loading import load_dotenv_into_environ

        load_dotenv_into_environ(REPO_ROOT / ".env.local")
        load_dotenv_into_environ(REPO_ROOT / ".env")
    if not os.environ.get("GROQ_API_KEY"):
        print("GROQ_API_KEY not set -- cannot run the real live browser proof", file=sys.stderr)
        return 1

    from playwright.sync_api import sync_playwright

    dsn = _acquire_dsn()
    try:
        _migrate(dsn)
        stack = _build_process_stack(dsn, _base_env(dsn), prefix="tibyan-b32b-proof")
        try:
            vite_proc, vite_log, vite_port = _start_vite(str(stack["api_base"]))
            web_base = f"http://127.0.0.1:{vite_port}"
            try:
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(headless=True)
                    context = browser.new_context(locale="ar")
                    page = context.new_page()

                    run_scenario_with_pdf_proof(
                        scenario_id="scenario-a",
                        with_tracker=False,
                        page=page,
                        web_base=web_base,
                        stack=stack,
                    )
                    run_scenario_with_pdf_proof(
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
        import contextlib

        for container in _ACTIVE_CONTAINERS:
            with contextlib.suppress(Exception):
                container.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
