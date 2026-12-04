# DEPLOY-STABLE — a stable public URL for the real stack

A real ngrok tunnel from the owner's static dev domain
(`matted-remember-crushable.ngrok-free.dev`, ngrok free plan) to the
real stack running NATIVELY on this PC (not Docker images — see "Why
native, not Docker" below), auto-started at logon and watched by a
`/healthz` watchdog.

**Public URL:** https://matted-remember-crushable.ngrok-free.dev
(verified live, 2026-11-28 — see `doc/phases/DEPLOY-STABLE-report.md`
for the actual acceptance results).

## Why native, not Docker

A `docker-compose.prod.yml`-based deploy (real multi-service Docker
images: Postgres/api/worker/agent_api/scanner/web+nginx, one public port)
exists and still works (`deploy/docker-compose.prod.yml`, `deploy/
nginx.conf`) — it was the first approach tried here, but building all 6
images from scratch on this exact machine, under genuinely throttled
network (~130 kB/s observed, plus a ~150-200MB Chromium download for the
scanner image) made it too slow to deliver in the time available. The
NATIVE path reuses this project's own already-proven, already-built
local-dev stack (`scripts/start-local.sh`: real Postgres container +
real `api`/`worker`/`agent_api`/scanner processes, real Chromium already
installed) plus the real PRODUCTION web build (`npm run build`, not the
dev server) served through a tiny real reverse proxy
(`scripts/tunnel-proxy.mjs`, plain Node `http`, no new dependency) —
nothing here needed a fresh build, so it came up in minutes, not
tens of minutes. The Docker path remains available and documented for
whenever a from-scratch image build is not time-constrained; both are
driven by the SAME `deploy/.env.deploy`/`.env.local` secrets.

## What's exposed, what isn't

Only ONE port is tunneled: `scripts/tunnel-proxy.mjs`'s own port (`:8787`
by default, `TUNNEL_PROXY_PORT` env var), which serves the real
production web build (`apps/web/dist`, built by `npm run build`) at `/`
and reverse-proxies `/api` + `/healthz` + `/readyz` to the real `api`
process on `:8000`, same-origin, with real streaming (no response
buffering — Node's own `http` pipes the upstream response directly, so
`GET /audits/{id}/stream`'s Server-Sent Events are never held back).
`agent_api` (`:8100`) and Postgres (`:5433`) are never reachable from the
tunnel at all — nothing in `tunnel-proxy.mjs` forwards to those ports,
and ngrok is only ever pointed at `:8787`.

Every real gate stays active: the authorized-domains allowlist + SSRF
checks (`tibyan.scanner.ssrf`/`core.authorized_domains`) run before any
`mode="live"` fetch; `POST /audits` keeps its real rate limit
(`TIBYAN_RATE_LIMIT_MAX_REQUESTS`); lab fixtures are served from this
same machine and `DemoPage`/the report's own footer label them plainly
as a demo/test environment; no response, log, or UI surface prints a raw
secret (checked with `deploy/scan_secrets.py` against this whole repo,
and manually against `docker compose logs`).

## ngrok free plan — what this means in practice (checked live, 2026-11-28)

Source: https://ngrok.com/docs/pricing-limits/free-plan-limits (official
docs, fetched live).

- **One dev domain per account**, assigned once and stable across
  restarts — exactly `matted-remember-crushable.ngrok-free.dev`, never a
  random new URL (`ngrok http --url=https://<domain> <port>` always
  reconnects to the same one).
- **Up to 3 concurrent online endpoints** — we use exactly 1.
- **Monthly quotas** (reset each billing cycle): 1 GB data transfer out,
  20,000 HTTP requests, 5,000 TCP connections. **Rate limits**: 4,000 HTTP
  requests/min. No endpoint timeout — a long-lived SSE connection can
  stay open indefinitely.
- **Browser interstitial**: free-tier HTTP endpoints show an interstitial
  page to `GET` requests carrying a browser `User-Agent` (deters
  phishing). It does **not** show for non-browser clients (`curl`,
  webhooks) or WebSocket upgrades. A human visiting the site clicks
  **Visit Site** once; ngrok then sets a cookie that suppresses the
  interstitial for that domain for 7 days — and because our own web
  app's API calls are same-origin (relative `/api/...` URLs through the
  SAME tunneled domain, `apps/web/src/lib/api.ts`'s own documented
  production shape), that cookie covers them too, including the
  real `EventSource`/SSE call to `/api/v1/audits/{id}/stream`. **In
  practice: only the very first page load by a given browser needs that
  one click; everything after (including the live SSE progress and every
  subsequent visit for 7 days) just works.** This was NOT worked around
  with a header or config flag — the one-click-then-cookie behavior is
  ngrok's own documented, intended mechanism, and nothing in this repo
  hides or defeats it.

## Starting it

### First time (as the machine's owner, once)

```powershell
cd G:\project2\project
# Optional: set NGROK_AUTHTOKEN in .env.local (never commit it) if you
# want start.ps1 to (re-)configure it on every run. Checked live on this
# machine: ngrok already has a token saved in its own user config
# (from an earlier manual `ngrok config add-authtoken`), so this step can
# be skipped entirely -- start.ps1 falls back to that existing config.
powershell -ExecutionPolicy Bypass -File deploy\stable\register-task.ps1
```

`register-task.ps1` registers two Task Scheduler entries:
`TibyanStableStart` (runs `start.ps1` at logon, retries 3x on failure)
and `TibyanStableWatchdog` (runs `watchdog.ps1` every 5 minutes,
indefinitely — it checks the public `/healthz` and re-runs `start.ps1`
if it's unreachable).

**Disable sleep/hibernate while plugged in** (Task Scheduler triggers do
not fire while the PC is asleep): Settings → System → Power & battery →
Screen and sleep → set "When plugged in, put my device to sleep" to
**Never**. (Screen can still turn off; only sleep/hibernate must be off.)

### Manual restart (3 commands)

```powershell
cd G:\project2\project
powershell -ExecutionPolicy Bypass -File deploy\stable\stop.ps1
powershell -ExecutionPolicy Bypass -File deploy\stable\start.ps1
```

(`stop.ps1` is optional if nothing is currently running — `start.ps1` is
idempotent either way.)

## Files

- `deploy/stable/start.ps1` — brings up the real stack + ngrok tunnel.
- `deploy/stable/stop.ps1` — stops the tunnel + stack (keeps DB data).
- `deploy/stable/watchdog.ps1` — the `/healthz` check + auto-restart.
- `deploy/stable/register-task.ps1` — registers the two Task Scheduler
  entries above.
- `deploy/stable/logs/` — `ngrok.log`, `ngrok.err.log`, `watchdog.log`
  (git-ignored — may contain IPs/paths, never secrets; `start.ps1` never
  writes a secret value to any log).

## Acceptance evidence

See `doc/phases/DEPLOY-STABLE-report.md` for the actual results of
testing the checklist below against the live public URL (home/nav pages,
a full lab audit over SSE, blocked-case rejections, `/healthz`, URL
identity across a tunnel restart, and the key-leak scan) — filled in
honestly, including anything that did not pass and why.
