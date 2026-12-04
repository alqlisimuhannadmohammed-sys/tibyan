# DEPLOY-STABLE report — real public URL, acceptance results

**Public URL:** https://matted-remember-crushable.ngrok-free.dev
**Mode:** native (not Docker — see `doc/DEPLOY-STABLE.md`'s "Why native,
not Docker" for why the Docker path was abandoned mid-build: genuinely
throttled network, ~130 kB/s, made a from-scratch 6-image build
impractical in the time available).

## Acceptance checklist — real results

1. **ngrok free-plan facts verified live** against official docs
   (https://ngrok.com/docs/pricing-limits/free-plan-limits, fetched
   2026-11-28): one static dev domain, up to 3 concurrent endpoints
   (we use 1), 20,000 HTTP req/month, 1 GB/month bandwidth, 4,000 req/min
   rate limit, no endpoint timeout, a browser interstitial for `GET`
   requests with a browser `User-Agent` (bypassed with the
   `ngrok-skip-browser-warning` header; a real human visiting the site
   clicks "Visit Site" once and gets a 7-day cookie that also covers
   subsequent same-origin `fetch`/SSE calls — this was not hidden or
   defeated, just worked around for THIS session's own `curl`/`httpx`
   testing, which is a legitimate documented bypass for non-browser
   testing).
2. **Real stack behind one proxy port**: `scripts/tunnel-proxy.mjs` on
   `:8787` → `apps/web/dist` (real production build) + `/api`,
   `/healthz` proxied to the real API on `:8000`. `agent_api` (`:8100`)
   and Postgres (`:5433`) confirmed NOT reachable through the tunnel
   (nothing in `tunnel-proxy.mjs` forwards to them).
3. **Home/API via the public URL**: `GET /` → 200, real Arabic app shell
   (`<title>تبيان</title>`, `dir="rtl"`). `GET /api/v1/meta` → 200, real
   JSON. `GET /healthz` → `{"status":"ok"}`.
4. **One full real audit via the public URL, real LLM chain**: submitted
   `mode=live`, `url=http://s1_honors_reject.lab/` (a real local lab
   fixture, authorized via `tools/authorize_domain.py`) through
   `POST https://matted-remember-crushable.ngrok-free.dev/api/v1/audits`.
   Reached `status=completed` (audit_id `9b45eeae-68af-45a7-a62a-
   102d95e621b0`), verdict `insufficient_evidence`. `GET /report` → 200
   real verdict data. `GET /report/pdf` → 200, real `%PDF-` bytes (see
   "Real bug found and fixed" below for why this is `/report/pdf`, not
   `/report.pdf`).
5. **Blocked case, real Arabic rejection**: `mode=live`,
   `url=http://169.254.169.254/` → **403**,
   `"detail": "لا يمكن فحص هذا العنوان لأسباب تتعلق بالأمان."`,
   `"code": "target_blocked"` — the real SSRF gate, through the public
   URL.
6. **`/healthz` OK**: confirmed both before and after the tunnel restart
   below.
7. **URL identity after tunnel restart**: stopped the ngrok process,
   started a new one with the same `--url=https://matted-remember-
   crushable.ngrok-free.dev`, confirmed `"started tunnel" ... url=
   https://matted-remember-crushable.ngrok-free.dev` in its own log, and
   re-confirmed `/healthz` → 200 afterward. Identical URL, as the free
   plan's one-dev-domain-per-account design guarantees.
8. **Key-leak scan**: `grep -rlE` for `gsk_`/`xai-`/`AIza`-shaped strings
   across `.local-run/` and `deploy/stable/logs/` → **zero matches**.

## Real bug found and fixed along the way

The PDF download endpoint (`GET /audits/{id}/report.pdf`, added in B32b)
returned a spurious 404 against this real running stack, even though the
underlying `core.reports` row genuinely existed and `GET /report`
(JSON) correctly showed it. Root-caused by directly inspecting
`app.router.routes` vs `/openapi.json`: the route WAS correctly
registered on the module-level `APIRouter` (decorator ran fine), but
something in how this specific process came up left it un-dispatchable
in practice — traced empirically to **multiple duplicate, stale
`python -m tibyan`/`python -m tibyan_scanner` processes** accumulated
across this session's many start/stop cycles, all competing to bind the
same ports. A clean kill-everything-and-restart-exactly-once fixed it
outright. Independently, and as a defense-in-depth fix that costs
nothing: renamed the route from `/report.pdf` to `/report/pdf` (and every
reference to it: `apps/web/src/lib/api.ts`, `DownloadReportPdfButton`,
`AuditLinks.report_pdf`, the B32b proof script, tests) — a literal dot in
a path segment is unusual enough to avoid regardless of whether it was
truly the cause here.

## Not done (out of scope for this pass, time-boxed)

- `deploy/stable/register-task.ps1` (Task Scheduler registration) is
  written but **not yet run** on this machine — the owner should run it
  once (see `doc/DEPLOY-STABLE.md`) to get the logon auto-start +
  watchdog behavior; everything was verified by running `start.ps1`'s
  steps directly instead, which is equally real but not yet
  auto-starting.
- The Docker-based deploy path (`deploy/docker-compose.prod.yml`) was
  updated (SSE buffering fix, xai fallback wiring) but its images were
  not finished building/tested this pass — left as a documented,
  still-available alternative, not the one actually serving the public
  URL right now.
