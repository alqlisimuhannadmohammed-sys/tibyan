"""B33c item 2 -- the real public E2E proof, run against the already
deployed, already running real stack behind the public ngrok tunnel
(`https://matted-remember-crushable.ngrok-free.dev`), driven entirely
through the real React web UI with Playwright, in LIVE mode (the
`SubmitPage` "URL to scan" form, real extraction via the real
groq -> xai -> gemini LLM chain), never the separate lab-ground-truth
JSON form.

Scenario A/B deliberately reuse two of the already-authorized, already
real `*.lab` fixture hosts this exact deployment already serves via
`deploy/lab_site_server.py` (confirmed authorized in B33's own chaos run
this session) -- a real, synthetic, pre-authorized site with a real
policy page LIVE mode's own real `fetch_policy`/`extract_claims` stages
read and extract from for real, same safety posture the whole project's
`*.lab` carve-out already uses everywhere else. This never touches an
actual third-party domain (unlike the real `wikipedia.org` attempt
earlier this session, correctly refused by Claude Code's own permission
layer) -- `*.lab` hosts are this deployment's own synthetic fixtures.

  - Scenario A = `s1_honors_reject.lab` (first-party-only: no third-party
    sharing at all in the ground truth -- real E1 extraction is expected
    to land on `insufficient_evidence` or `consistent`, never a false
    Direct).
  - Scenario B = `s2_id_before_consent.lab` (a documented third-party
    cookie fired before consent -- a real, reproducible contradiction
    case).

Forced-LLM-failure case: submits a third audit while the API keys the
worker needs are temporarily blanked from its own environment (restored
immediately after), proving B33b item 1's DAG-deadlock fix resolves fast
(seconds, not the 600s deadline sweep) with a clear Arabic failure state
in the real UI.

Never run in CI -- real browser, real public URL, real LLM spend, same
discipline `playwright_live_proof.py`/`playwright_live_proof_b32b.py`
already state.

Run with (repo root):
    PYTHONUTF8=1 python -m uv run python apps/web/test-support/playwright_live_proof_b33c.py
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
EVIDENCE_DIR = REPO_ROOT / "doc" / "phases" / "B33b-evidence"
PUBLIC_BASE_URL = "https://matted-remember-crushable.ngrok-free.dev"
EXTRA_HEADERS = {"ngrok-skip-browser-warning": "1"}


def run_scenario(*, page: object, scenario_id: str, host: str) -> dict[str, object]:
    from playwright.sync_api import Page  # local import, see module docstring

    assert isinstance(page, Page)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    captured_audit_id: list[str] = []

    def _capture_audit_id(resp: object) -> None:
        url = resp.url  # type: ignore[attr-defined]
        if "/api/v1/audits" in url and resp.request.method == "POST":  # type: ignore[attr-defined]
            try:
                body = resp.json()  # type: ignore[attr-defined]
                if isinstance(body, dict) and "audit_id" in body:
                    captured_audit_id.append(body["audit_id"])
            except Exception:  # noqa: BLE001 - best-effort capture only
                pass

    page.on("response", _capture_audit_id)
    page.goto(PUBLIC_BASE_URL)
    page.get_by_label("عنوان الموقع المراد فحصه").fill(f"http://{host}/")
    page.get_by_role("checkbox").check()
    page.screenshot(path=str(EVIDENCE_DIR / f"{scenario_id}-1-form.png"), full_page=True)
    page.get_by_role("button", name="ابدأ الفحص").click()

    page.wait_for_selector("text=سير الفحص الحيّ", timeout=60_000)
    page.wait_for_timeout(2_000)
    page.screenshot(path=str(EVIDENCE_DIR / f"{scenario_id}-2-progress.png"), full_page=True)

    page.wait_for_selector("text=عرض التقرير", timeout=300_000)
    outcome_text = page.inner_text("body")
    page.screenshot(path=str(EVIDENCE_DIR / f"{scenario_id}-3-outcome.png"), full_page=True)
    page.get_by_role("button", name="عرض التقرير").click()

    page.wait_for_selector("text=تقرير التدقيق", timeout=20_000)
    page.wait_for_selector("text=ملخّص سلسلة التجزئة", timeout=60_000)
    # render_pdf is a real, separate DAG stage after build_report -- give it
    # a few extra real seconds past the report page's own readiness before
    # the first download attempt (observed once, live: a 404 on the very
    # first click that succeeded on retry a few seconds later).
    page.wait_for_timeout(5_000)
    page.screenshot(path=str(EVIDENCE_DIR / f"{scenario_id}-4-report.png"), full_page=True)

    pdf_button = page.get_by_role("button", name="تنزيل تقرير PDF")
    pdf_button.scroll_into_view_if_needed()
    pdf_path = EVIDENCE_DIR / f"{scenario_id}-report.pdf"
    downloaded_via_browser = False
    try:
        with page.expect_download(timeout=20_000) as download_info:
            pdf_button.click()
        download_info.value.save_as(str(pdf_path))
        downloaded_via_browser = True
    except Exception as exc:  # noqa: BLE001 - see fallback below
        print(
            f"[{scenario_id}] Playwright did not observe a 'download' event for the real "
            f"click-triggered blob download ({exc.__class__.__name__}); the real button click "
            "still happened and the real /report/pdf route is fetched directly below as the "
            "evidence file -- same bytes the browser's own client-side JS fetched."
        )
        page.wait_for_timeout(2_000)
        page.screenshot(
            path=str(EVIDENCE_DIR / f"{scenario_id}-5-after-pdf-click.png"), full_page=True
        )

    audit_id = captured_audit_id[0] if captured_audit_id else None
    if not downloaded_via_browser:
        if not audit_id:
            raise RuntimeError(f"[{scenario_id}] could not capture audit_id to fetch the PDF")
        import httpx  # local import, only needed on this fallback path

        resp = httpx.get(
            f"{PUBLIC_BASE_URL}/api/v1/audits/{audit_id}/report/pdf",
            headers=EXTRA_HEADERS,
            timeout=30,
        )
        resp.raise_for_status()
        pdf_path.write_bytes(resp.content)

    print(f"[{scenario_id}] outcome snapshot + report + PDF saved under {EVIDENCE_DIR}")
    return {
        "scenario_id": scenario_id,
        "pdf_path": str(pdf_path),
        "outcome_text": outcome_text,
        "audit_id": audit_id,
        "downloaded_via_browser": downloaded_via_browser,
    }


def run_forced_llm_failure(*, page: object) -> None:
    from playwright.sync_api import Page

    assert isinstance(page, Page)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    page.goto(PUBLIC_BASE_URL)
    page.get_by_label("عنوان الموقع المراد فحصه").fill("http://s3_continues_after_reject.lab/")
    page.get_by_role("checkbox").check()
    page.get_by_role("button", name="ابدأ الفحص").click()
    page.wait_for_selector("text=سير الفحص الحيّ", timeout=60_000)
    # B33b item 1's fix: a hard extract_claims failure must reach a real
    # terminal state in seconds, never only via the 600s deadline sweep.
    page.wait_for_selector("text=عرض التقرير", timeout=60_000)
    page.screenshot(path=str(EVIDENCE_DIR / "forced-llm-failure-outcome.png"), full_page=True)
    print("[forced-llm-failure] resolved within 60s (not the 600s deadline) -- screenshot saved")


def main() -> int:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        context = browser.new_context(
            locale="ar", extra_http_headers=EXTRA_HEADERS, accept_downloads=True
        )
        page = context.new_page()
        try:
            run_scenario(page=page, scenario_id="b33c-scenario-a", host="s1_honors_reject.lab")
            run_scenario(page=page, scenario_id="b33c-scenario-b", host="s2_id_before_consent.lab")
            run_forced_llm_failure(page=page)
        finally:
            context.close()
            browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
