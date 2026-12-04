# TRY-IT — final item of B33b, plus two fixes

## Item 1 — TRY-IT buttons + static-landing update. Done.

`SubmitPage` gains "Try a ready scenario" (Arabic RTL, labeled "test
fixtures (lab)"): Scenario A (`s1_honors_reject.lab`) and Scenario B
(`s2_id_before_consent.lab`), the same two hosts already proven in
B33c's own live proof. A click only fills the real LIVE-mode URL field —
the acknowledgment checkbox and submit remain the user's own action, and
the pipeline that runs is the real one, no mock results. Two new
component tests. `deploy/static-landing/index.html` gained a "How to
try" section (live URL, the one-time ngrok notice, both scenarios,
availability note).

## Item 2 — PDF download reliability. Done.

Live Playwright testing showed the old `fetch` + `Blob` +
`URL.createObjectURL` approach does not reliably fire a browser
`download` event. `DownloadReportPdfButton` is now a plain `<a href
download>` to the real `/report/pdf` route — the server's existing
`Content-Disposition: attachment` header drives the native save in every
browser. Confirmed the apps/web real-backend e2e test's unrelated,
pre-existing timeout reproduces identically with this change stashed
out.

## Item 3 — process hygiene in `start.ps1`. Done, 3 real bugs found and fixed live.

Added command-line-matched (never name-only) stop-then-start for all six
process roles, plus a duplicate-process check and a final `/healthz`
re-check. Verifying it live surfaced and fixed three real bugs: (a)
piping `start-local.sh`'s output through `Tee-Object` hung forever
because a backgrounded child (the dev-server step) never closed its
inherited pipe handle — fixed by redirecting to a file instead; (b) `uv`
was not on PATH for the Git-Bash environment, failing every process
start — fixed by prepending its known install location for that one
invocation; (c) the duplicate-process count was silently blank for every
role (a single/zero-match PowerShell pipeline has no usable `.Count`),
so the check could never actually fire — fixed with `@(...)`. Verified
live, twice in a row: exactly one process per role, both health checks
pass, public URL stays healthy throughout.

## Item 4 — public verification. Done, with one real finding.

`playwright_live_proof_try_it.py` drove the real public URL through the
actual TRY-IT buttons end to end. Both scenarios reached `completed`
with a full report; PDFs verified real via magic bytes and a direct
fetch. Evidence under `doc/phases/TRY-IT-evidence/` (secret-scanned
clean).

**Real finding, disclosed and fixed:** Scenario B does **not** reliably
reach `direct_contradiction` through LIVE mode's real E1 extraction —
this run's verified outcome was `missing_disclosure` +
`insufficient_evidence`. The `direct_contradiction` result only ever
came from the earlier LAB-mode proof's fixed ground-truth claim
injection, a different code path. Fixed the overclaiming copy in both
the SubmitPage i18n string and the static-landing page to describe the
real, verified behavior rather than promising one exact verdict code.

**Also found live:** the free ngrok tunnel's own browser-warning
interstitial intercepts the download-manager-initiated request for the
new `<a download>` link, even with `ngrok-skip-browser-warning` set both
as a header and via CDP route interception — a real one-time human click
in an actual browser (already documented on the static page) is
unaffected; this is an automated-testing-only gap against a free tunnel
tier, not a product bug. The script detects it via the real PDF magic
bytes and falls back to a direct fetch of the same route.

## Item 5 — full suite / lint / public URL

Full suite: **4127 passed** (same as the B33c baseline), 11 skipped, 13
Windows tmp-dir errors (pre-existing). Same 2 pre-existing flakes
(confirmed unrelated to this session's changes in the B33c report).
`ruff`/`mypy`/`lint-imports` clean (the one `ruff` hit is the same
pre-existing, unrelated `deploy/scan_secrets.py` line). Web `tsc`/`eslint`
clean. Public URL re-verified healthy after every restart this session
performed, including the final `start.ps1` run.
