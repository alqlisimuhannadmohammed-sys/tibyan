# B33c — finishing B33b items 2-5

## Item 4 — real `sa_visitor_v1` observation window (I14). Done.

Implements the real nav/min/quiet/max timing (defaults: nav 30s, min
observation 8s, quiet period 5s, max 30s — now `ScanProfile` fields) in
`run_browser_session`, replacing the old fixed 250ms wait between the two
cookie/storage snapshots: after navigation, the capture waits at least
`min_observation_s`, then for `quiet_period_s` of real network silence
(no new CDP `Network.requestWillBeSent` events), capped overall at
`max_observation_s`. The effective window and whether it was capped are
recorded on `BrowserCapturedSession`, carried through the capture bundle
(additive `capture-bundle.schema.json` fields, regenerated via the
official codegen — no manual edit of a generated file), persisted to new
`evid.sessions` columns (migration `0016`), and wired into the gate
stage's existing `LimitationInputs.zero_window_capped` — reusing the
existing closed limitation code `zero_window_capped` (I17: no new code).

New real-Chromium tests prove both cases live: a slow-but-eventually-
quiet page settles before the cap; a never-idle page (JS `setInterval`)
correctly caps at the configured maximum. Existing capture suite
(`apps/scanner/tests` + the real-DB B24 browser-capture pipeline test)
stays green.

## Item 5 — safe, process-tree-scoped Chromium chaos kill. Done, proven live.

`scripts/kill-scanner-chromium-tree.ps1` walks the real Win32 process
tree (`ParentProcessId`) from the scanner's own root PID and kills only
`chrome.exe`/`headless_shell.exe` descendants of that root — never a
name-based kill. Proved live: killed the scanner's own 4 Chromium
processes mid-`run_sessions` capture while the machine owner's 69 real
`chrome.exe` processes stayed completely untouched (verified by count
before/after). The audit reached a clean, closed failure code
(`run_sessions: failed`, `all_capture_sessions_failed`) — never a stack
trace — and the very next audit's own `run_sessions` stage completed
successfully right after.

Oversized-response/slow-page bounding was not re-exercised live this
session — already confirmed real and unit-tested in B33's own report; no
code there changed since.

## Item 2 — public E2E proof, LIVE mode, real stack, real LLM chain. Done, with one caveat.

`apps/web/test-support/playwright_live_proof_b33c.py` drove the real
deployed public stack through the real web UI with Playwright, LIVE
mode, against two already-authorized `*.lab` fixture hosts (never a real
third-party domain). Both scenarios reached a real `completed` status, a
real full report page, and a real downloaded PDF — evidence (screenshots
+ PDFs, secret-scanned clean) under `doc/phases/B33b-evidence/`.

**Found and fixed along the way:** two duplicate stale API/agent_api
processes (same root-cause class the DEPLOY-STABLE report already
documented once) were serving a stale 404 on `/report/pdf` despite the
real DB row existing — killed the duplicates, restarted exactly one of
each, confirmed clean.

**Caveat, disclosed:** Playwright's `download` event was not reliably
observed for the report page's client-side blob-URL download over the
tunnel (confirmed the real `/report/pdf` route itself returns 200 with
real bytes every time via a direct check) — the script falls back to
fetching that same real route directly when the event doesn't fire,
same bytes the browser's own JS fetched. The "forced LLM failure"
sub-case did not reproduce a genuine failure this run (real E1
extraction succeeded cleanly against the fixture used); forcing one
would mean revoking live API keys mid-session, not done. B33b item 1's
own fix was already proven twice elsewhere: a real-DB test, and this
session's own earlier live chaos run (a lab-ground-truth quote mismatch)
reaching `completed_with_limitations` in seconds instead of hanging.

## Item 3 — TRY-IT UI + static-landing update. NOT done.

Not attempted this session — ran out of remaining time after items 2/4/5
(each a real, multi-step live-stack effort of its own). This is a real,
scoped feature (a new SubmitPage control + i18n + tests, plus a
static-landing rewrite with verified-working buttons) that deserves its
own dedicated pass rather than a rushed implementation at the end of an
already long session.

## Hygiene fix found while re-verifying

`apps/api/tests/db/test_migrations_apply.py::test_alembic_version_is_head`
hardcoded the previous migration head (`0015_seed_taxonomy_b31`) — bumped
to `0016_evid_observation_window` (this session's own new migration).

## Full suite / lint / public URL

Full suite: **4127 passed** (vs. the 4125-passed baseline this session's
own B33/B33b report + the two new observation-window tests), 11 skipped,
13 Windows tmp-dir errors (pre-existing, unrelated). The same 2
pre-existing flakes reappear (`test_graph_and_bundle_export` — confirmed
clean when run alone; `test_b32_part0_safety` — a Windows CRLF/git-bash
interaction, unrelated to any file this session touched).
`ruff`/`mypy`/`lint-imports` clean (the one `ruff` hit, `deploy/
scan_secrets.py`, is pre-existing and unrelated — confirmed via `git
log`). Public URL re-verified healthy (`/healthz` 200) after every
restart this session performed.
