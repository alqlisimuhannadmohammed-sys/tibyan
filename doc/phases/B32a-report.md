# B32a report — live submission UI, Arabic report, browser proof

## B32a-FIX update (same day): root cause found and fixed, proof completed

The "environment blocker" described below turned out to have a real,
fixable root cause, not just contention. The DEPLOY-OCI fix's
`channel="chromium"` (meant for ARM64 production only, where
`chromium-headless-shell` isn't available for the pinned revision) was
applied unconditionally in `browser_session.py`, forcing every launch —
including on this Windows dev machine — to resolve Playwright's
`getExecutableName()` to the FULL `chrome.exe` build instead of
`chromium-headless-shell` (the default for a headless launch with no
`channel` set). Verified directly, bypassing Playwright entirely:
launching that exact `chrome.exe` as a plain Windows process fails with
*"the application has failed to start because its side-by-side
configuration is incorrect"* — a real local Visual C++ runtime/SxS
problem with that one binary, unrelated to Playwright, sandboxing, load,
or this project's code. `chromium-headless-shell` launches here without
issue.

**Fix:** `_chromium_channel_for_this_platform()` in `browser_session.py`
returns `"chromium"` only when `platform.machine()` is `aarch64`/`arm64`,
`None` everywhere else — production ARM64 keeps its exact previous
behavior (`channel="chromium"` + `chromium_sandbox=True`, sandbox never
weakened), everywhere else gets Playwright's own working default. New
`test_browser_session_chromium_channel.py` (7 tests): platform-gated
resolution + an AST guard that both `launch()` call sites use the helper,
never a hardcoded literal.

**Verified:** the single capture test that failed 4 times now passes; all
8 previously-failing real-Chromium tests pass; full suite is now
**4116 passed / 0 failed / 13 errors (same pre-existing Windows tmp-dir
`PermissionError`, unrelated) / 11 skipped** (vs. 4101/8/13/11 before the
fix). `ruff`/`mypy`/`lint-imports` (7/7 contracts) clean.

**Part C proof, now complete with real outcomes:** re-ran
`playwright_live_proof.py` after the fix — both scenarios reached a real
`completed` status this time. Scenario A: `insufficient_evidence: 1`
(first-party-only claim, matches the established B30/B31 ground truth —
never reaches Direct). Scenario B: `direct_contradiction: 1,
missing_disclosure: 1` (real third-party tracker cookie, matches the
established ground truth exactly). Both report pages show the full real
chain: verbatim quote, gate checklist, limitations (including
`consent_state_not_tested`/`vantage_unverified`), evidence graph, consent
matrix, coverage, a real manifest (`sha256_hex`/`template_version`/
`created_at`), and the methodology note. Screenshots in
`doc/phases/B32a-evidence/` were overwritten in place with this real run's
output (same 9 filenames as before, now showing real completions instead
of the diagnosed `failed` state).



## STEP 0 — inventory (what already existed)

`apps/web` already had real, non-mock pages: `SubmitPage.tsx` posted real
`POST /api/v1/audits` for `mode: "live"`/`"lab"` with a required
authorization checkbox and Arabic `ProblemBanner` error display;
`StatusPage.tsx` drove real SSE (`GET /audits/{id}/stream`) with Arabic
stage names and a cancel button; `ResultPage.tsx` rendered real verdicts
(`GET /audits/{id}/verdicts` + `/verdicts/{id}`) with verbatim quotes,
evidence tables, and limitations (generic, so `consent_state_not_tested`/
`vantage_unverified` already render — no special-casing needed);
`DemoPage.tsx` was already real saved-audit replay, not mock data.
`GET /audits/{id}/report` existed server-side (`routes_audits.py`) but no
frontend code called it yet.

## Part A — live submission UI

- Added a pasted-policy-text field to `SubmitPage` (`documents.policy_text`)
  — the backend already supported it, the form just never exposed it.
- Fixed stale "live scan unavailable, E1 not built" copy on the home page
  and methodology page (`strings.ts`): E1 has been real since B29/B30; the
  UI text had not caught up, which is itself a kind of dishonest status
  reporting this project's own discipline forbids.
- Blocked cases (SSRF/non-authorized domain) already surfaced as a real
  Arabic `target_blocked` rejection via `ProblemBanner` — verified live,
  screenshot below.

## Part B — Arabic report from real data

- Added `getReport`/`ReportOut`/`ReportVerdictOut`/`GateConditionOut` to
  the web client and types.
- `ResultPage` now renders a real manifest/hash-chain summary (format,
  template_version, sha256_hex, created_at) once `run_build_report` has
  written it, an honest "not built yet" message before that, and a short
  methodology note (no I6/I12 wording — verified by a dedicated test).
  Everything else the ticket asked for (verdict labels, verbatim quotes,
  evidence refs, limitations, "demo environment" footer) was already real.

## Part C — tests + browser proof

New component tests: `ResultPage.test.tsx` (manifest rendering, honest
404 fallback, no banned wording) and an extra `SubmitPage.test.tsx` case
(pasted `policy_text` actually sent). Full web suite: **59/59 passing**.

New `apps/web/test-support/playwright_live_proof.py`: a standalone script
that builds the real separate-process stack (isolated Testcontainers
PostgreSQL, real `tibyan`/`tibyan.worker`/`tibyan.agent_api`/
`tibyan_scanner` processes, a real lab site + third-party tracker server),
starts a real `vite` dev server, and drives it with a real Chromium
(Playwright) through the actual React UI for scenarios A and B plus one
blocked case. `vite.config.ts`'s dev proxy target is now overridable via
`TIBYAN_API_PROXY_TARGET` so this script can point it at its own ephemeral
API port without colliding with another dev stack already running on this
shared machine (ports 3000/8000/8100 were already in use by a concurrent
session when this ran).

**Result, run 4 times:** the browser layer itself works end to end —
real form submission, real SSE progress with Arabic stage names, a real
Arabic `target_blocked` rejection for the blocked case — but all 4 runs
hit the SAME real, reproducible failure one layer down: the scanner's own
`playwright.chromium.launch()` (inside `apps/scanner/tibyan_scanner/
capture/browser_session.py`) failed with `BrowserType.launch: spawn
UNKNOWN` on every `fetch_policy`/`run_sessions` job, so the audit reached
`failed`, not `completed`/`direct_contradiction`. Diagnosed directly (a
temporary debug patch, reverted before committing — `git diff` confirms no
net change to `__main__.py`): a standalone Chromium launch succeeded, and
this proof's OWN Chromium (driving the UI) launched successfully every
time — only the scanner's nested launch failed, consistently, across 4
separate runs. The full Python suite run the same session independently
reproduced the identical `spawn UNKNOWN` error in 8 pre-existing real-
Chromium tests unrelated to this ticket (`test_b24_browser_capture_
pipeline_e2e.py`, `test_capture_browser.py`, etc.), and this machine was
running 56-57 concurrent Chrome/Node processes at the time (other
sessions' own work) — strong evidence this is shared-machine Chromium
spawn contention, not a defect in this session's changes. Not fixed here
(outside this ticket's scope and not caused by it); flagged for whoever
investigates next.

Screenshots saved under `doc/phases/B32a-evidence/` (9 files, no secrets
visible): `scenario-a-1-form`/`scenario-b-1-form` (real form, pasted lab
URL, authorization checked), `scenario-a-2-progress`/`scenario-b-2-progress`
(real SSE stage timeline, Arabic names, showing the real failure codes
above), `scenario-a-3-outcome`/`scenario-b-3-outcome`, `scenario-a-4-report`/
`scenario-b-4-report` (the real report page for a `failed` audit — proves
Part B's honest-failure rendering, not the full completed-verdict chain),
`blocked-case-rejection` (real Arabic `target_blocked` rejection banner).

## Regression

Full suite: **4101 passed, 8 failed, 13 errors, 11 skipped** (vs. the prior
session's baseline of 4104 passed + the 13 pre-existing Windows tmp-dir
`PermissionError`s). The 13 errors are exactly that same pre-existing
tmp-dir issue (verified: identical `PermissionError` on
`pytest-of-Muhannad Mohammed`). The 8 failures are the real-Chromium spawn
contention above, reproduced in isolation too (still failing with the
same error after the full run finished) — not a regression from any file
this session changed (none of it touches `browser_session.py`/scanner
internals). `ruff check .`, `uv run mypy`, `lint-imports` (7/7 contracts
kept), `npm run lint`, `npm run typecheck`, `npx jscpd` all clean; the
project's own `deploy/scan_secrets.py . ` secret scan found only
gitignored files (`.env`/`.env.local`/`tools.txt.txt`/`deploy/.env.deploy`)
and the existing deliberately-fake-key-shaped redaction test fixture.

## Follow-up (not this ticket)

Diagnose the Chromium `spawn UNKNOWN` failure under concurrent load — if
reproducible outside a busy shared dev machine, it would also block B32b's
PDF/full-proof work.
