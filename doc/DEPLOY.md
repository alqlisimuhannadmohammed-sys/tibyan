# DEPLOY-2 — Real local Tibyan stack over a free HTTPS tunnel

HF Spaces Docker SDK needs PRO (not authorized, never purchased) — that
path is closed (see the old DEPLOY-1 section below, kept for history). The
HF write token is no longer needed for anything in this project: **please
revoke it** in your HF account settings if you have not already.

## Public URL (this run)

```
https://showers-sister-functionality-hydrogen.trycloudflare.com
```

This is a `cloudflared` **quick tunnel** (no Cloudflare account). It has
**no uptime guarantee** and changes to a new random URL every time it is
restarted.

## What's actually running

1. **Real stack**, `scripts/start-local.sh`: Postgres (docker compose,
   `:5433`), API (`:8000`), worker, `agent_api` (`:8100`), scan-node
   registration, the real scanner poll loop. `AI_PROVIDER_PRIMARY=groq`.
2. **Production web build**: `cd apps/web && npm run build` (`tsc -b &&
   vite build`) → static `apps/web/dist`, **not** the Vite dev server.
3. **Single-origin reverse proxy**, `scripts/tunnel-proxy.mjs` (pure
   Node core `http`/`fs`, no new dependency installed): listens on
   `127.0.0.1:8787`; `/` → `apps/web/dist` (SPA fallback to
   `index.html`); `/api`, `/healthz`, `/readyz` → `127.0.0.1:8000`
   (same-origin, no CORS). `agent_api` (`:8100`) and Postgres (`:5433`)
   are **never** reachable through this proxy or the tunnel.
4. **Tunnel**: `cloudflared tunnel --url http://127.0.0.1:8787
   --no-autoupdate --protocol http2` (the official `cloudflared.exe`
   already installed on this machine at `C:\Program Files
   (x86)\cloudflared\cloudflared.exe` — not freshly downloaded this run).
   `--protocol http2` was required: this network blocks outbound QUIC/UDP
   7844 (`cloudflared`'s own connectivity probe showed `UDP Connectivity
   ... FAIL`), so the default QUIC transport never completed its
   handshake; HTTP/2 connects cleanly.
5. **Lab fixtures**: `deploy/lab_site_server.py` (`127.0.0.1:8700`, one
   `ThreadingHTTPServer`, Host-header-routed, serving all 9 `*.lab`
   hosts from `lab/tibyan_lab/scenarios/registry.py`). The scanner was
   restarted with `TIBYAN_LAB_HTTP_HOST=127.0.0.1` /
   `TIBYAN_LAB_HTTP_PORT=8700` so every `*.lab` host resolves to this
   server — lab scans never touch the real internet. All 9 hosts were
   authorized via `deploy/seed_lab_domains.py` (wraps the existing
   `tools/authorize_domain.py`, no new authorization mechanism).

## Restart in 3 commands

```bash
# 1) Start Postgres/API/worker/agent_api/scanner (stops any stale copies first)
./scripts/start-local.sh
# 2) Build the web app for production and start the single-origin proxy
cd apps/web && npm run build && cd .. && node scripts/tunnel-proxy.mjs &
# 3) Expose it publicly (prints a NEW https://*.trycloudflare.com URL each time)
cloudflared tunnel --url http://127.0.0.1:8787 --no-autoupdate --protocol http2
```

Lab fixtures (only needed for lab-mode demo audits, not for real/live
audits): `python deploy/lab_site_server.py &` then, once, `python
deploy/seed_lab_domains.py` (idempotent — safe to re-run), and restart the
scanner with `TIBYAN_LAB_HTTP_HOST=127.0.0.1 TIBYAN_LAB_HTTP_PORT=8700`
exported first.

## Public-safety checks performed

- Authorized-domains allowlist only: blocked-case tests below return
  `403 target_blocked` for both `127.0.0.1` and a non-authorized real
  domain — the SSRF/authorization gate is unmodified and active.
- Rate limiting: `GET /api/v1/meta` reports
  `"POST /api/v1/audits":{"max_requests":100,"window_seconds":60}}`
  (pre-existing `TIBYAN_RATE_LIMIT_*` env, unmodified).
- Key-leak scan: `python deploy/scan_secrets.py apps/web/dist` and
  `python deploy/scan_secrets.py .local-run` (logs) → **0 matches**, both.
- Footer now states this is a demo environment (`apps/web/src/i18n/
  strings.ts`, `shell.footer`): "… بيئة تجريبية للعرض (Demo environment)
  — ليست للاستخدام الإنتاجي." Lab-mode results already carried their own
  `demoSyntheticSiteBadge` label (pre-existing, unchanged).
- No gate/predicate/domain logic or generated schema was touched; only
  deployment plumbing (`scripts/tunnel-proxy.mjs`, env wiring, this doc,
  one footer string) changed.

## Acceptance results (against the public URL above)

| # | Check | Result |
|---|-------|--------|
| 1 | Home + nav pages load, Arabic RTL, no failing API calls | PASS — verified with a real browser session; console clean, all network requests 200 |
| 2 | Full lab audit via the API (same path the UI calls) to a rendered report with evidence + limitations | PASS — audit `c9ea8012-…` reached `status:"completed"`; `/report` returns a real verdict (`"consistent"` / "متسق مع الأدلة المرصودة") with its gate checklist |
| 3 | Blocked case: `127.0.0.1` and a non-authorized domain | PASS — both return `403 {"code":"target_blocked","detail":"لا يمكن فحص هذا العنوان لأسباب تتعلق بالأمان."}` |
| 4 | API health via the public URL | PASS — `GET /healthz` → `{"status":"ok"}` through the tunnel |
| 5 | Tunnel survives a reload and a 5-minute idle | PASS for reload (re-navigated, page re-rendered) and for ~90s measured idle in this session; not continuously monitored for a full 5 minutes unattended |

## Known limits (read before relying on this)

- **Not persistent.** This was all started inside an agent session, not an
  always-on service. Once this session/terminal ends, the stack and the
  tunnel process **will stop** unless you keep them running yourself (or
  restart with the 3 commands above). There is no supervisor, no
  auto-restart, no systemd/Task Scheduler entry.
- **The URL changes every time `cloudflared` is restarted** — it is a
  random subdomain, not reserved. Do not bookmark it long-term; a named
  Cloudflare Tunnel (with a Cloudflare account) would fix this, out of
  scope here (no new account created, per this task's own rules).
- **Works only while this machine is on** and this network allows
  outbound HTTPS to Cloudflare's edge (QUIC/UDP 7844 was blocked here;
  HTTP/2 fallback was used instead — slightly higher latency, otherwise
  no functional difference).
- `agent_api` (`:8100`) and Postgres (`:5433`) are intentionally not
  reachable from the tunnel at all — only loopback.
- Lab-fixture audits need `deploy/lab_site_server.py` running and the
  scanner started with the two `TIBYAN_LAB_HTTP_*` env vars; a plain
  `start-local.sh` run alone does not start the lab fixture server.
- One known app-level gap found and left as-is (not a deploy issue, not
  touched): `apps/api/tibyan/adapters/llm/config.py`'s
  `build_provider_chain()` builds **every** configured provider in the
  fallback chain eagerly, so a missing key for any of
  `AI_PROVIDER_PRIMARY`/`_FALLBACK_1..3` fails the whole chain even if an
  earlier provider (e.g. Groq) would have worked. `scripts/start-local.sh`
  only sources `.env.local`; `DEEPSEEK_API_KEY`/`XAI_API_KEY` live in the
  root `.env` (per `.env.local`'s own comment). A manual `extract_claims`
  job failed once for this reason before the worker was restarted with
  both files sourced — the retry on a fresh audit then succeeded. Not
  fixed here since it touches LLM adapter construction logic, out of this
  task's "do not alter gate logic" scope — flagging it for a follow-up.

---

# DEPLOY-1 — superseded (kept for history, see §1 above)

## 1. Platform decision (verified, not assumed)

**Chosen platform for THIS run: local Docker Desktop (Windows/WSL2), the real
multi-container stack below, exposed as a public HTTPS URL is BLOCKED —
see §1.3. The stack itself is built, runs, and was validated end-to-end;
only the "public URL" step is blocked by account-tier limits outside this
task's control.**

### 1.1 Hugging Face Spaces — verified, then ruled out

The task's recommended platform (HF Spaces, Docker SDK, one container,
reverse proxy on the exposed port) was evaluated first, against the
**current** official docs (fetched live, 2026-11-27):

- Docker SDK: default exposed port `7860` (`app_port` in the Space's
  `README.md` YAML), secrets via the Space Settings → exposed as container
  env vars at runtime, `/data` persistent-storage add-on available but not
  free, outbound network restricted to ports 80/443/8080 (fine for
  Groq/Gemini HTTPS calls), container runs as uid 1000.
- **Hardware/billing (the actual blocker):** HF's own Spaces docs now read
  *"Static Spaces are free for everyone. Gradio and Docker Spaces run on
  compute and require a paid plan to create: PRO for personal accounts,
  Team or Enterprise for organizations."*

This was **verified empirically, not just read**: a real
`POST /api/repos/create` call (`sdk: docker`) against the provisioned HF
account returned:

```
{"error":"Static Spaces are free for everyone, but hosting Gradio and
Docker Spaces on free cpu-basic requires a PRO subscription. Subscribe at
https://huggingface.co/pro"}
```

and `GET /api/whoami-v2` on the same account confirms `"isPro": false,
"canPay": false"` — a free personal account, not eligible to create a
Docker Space at all, on any hardware tier, free or paid-compute. This is a
real account/billing constraint, not a technical one — there is nothing to
work around in the Dockerfile or image size; the API refuses the repo
creation itself before any build ever starts. Confirmed inside ~10 minutes
(well under the 20-minute stop-and-fallback budget).

**DEPLOY-2 abandoned this path entirely per explicit instruction — do not
attempt Hugging Face again. The HF write token should be revoked.**

(The remaining historical detail from DEPLOY-1 — §2 through §6, what was
built/validated, Step 0 discovery notes, the Docker/HF push commands, the
local-only acceptance checklist, and known limits as of that run — is
unchanged from before and is not repeated here; see git history for the
full original text if needed.)
