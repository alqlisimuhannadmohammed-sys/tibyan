# DEPLOY-OCI — permanent production deployment on Oracle Cloud Always Free

Builds on DEPLOY-1 (`deploy/docker-compose.prod.yml`, `apps/*/Dockerfile`,
`deploy/entrypoint_*.sh` — reused unchanged) and DEPLOY-2 (real local run,
lab-fixture pattern, footer/demo-label discipline — reused unchanged). See
`doc/DEPLOY.md` for that history. Nothing here was created without
fetching the official source live, running the real local stack, or
inspecting a real running process — see the evidence inline. **No Oracle
account was created, no payment detail entered, no cloud account accessed**
— every cloud-side action below is a numbered manual step for you.

---

## §1 — Verified facts (official sources, fetched 2026-11-27/28)

### Always Free Ampere A1 compute
Source: <https://docs.oracle.com/en-us/iaas/Content/FreeTier/resourceref.htm>
(fetched 2026-11-27; page footer "Copyright © 2026, Oracle and/or its
affiliates").

- **1,500 OCPU-hours + 9,000 GB-hours of memory per month**, free, for
  `VM.Standard.A1.Flex`. Continuous use = **2 OCPUs / 12 GB RAM** total.
  (Oracle **halved** this in 2026 from the widely-quoted 4 OCPU/24 GB —
  independently corroborated by multiple 2026 community/press reports
  found via search; treat 4/24 as stale wherever you see it.)
- Split across **one or two instances** (e.g. one 2-OCPU/12GB VM, or two
  1-OCPU/6GB VMs) — this deployment uses **one** VM (simpler, and this
  stack needs them all on one network anyway, §2).
- Boot volume: page states both "minimum 47 GB" (A1 section) and "minimum
  50 GB" (Block Volume section) — an inconsistency in Oracle's own page;
  plan for **50 GB**, well inside the 200 GB Always Free block-storage
  total.
- Available in any availability domain **except South Korea North
  (Chuncheon)** — pick a region with real A1 capacity (see "out of
  capacity" below).
- **Outbound data transfer: 10 TB/month free**, all shapes combined — not
  a real constraint for a single-site audit tool.

### "Out of capacity"
Not on Oracle's own resourceref page (not a documented SLA) — this is a
widely and consistently reported real-world behavior (Oracle community
forums, 2023–2026): A1 capacity is genuinely scarce in popular regions:
`VM.Standard.A1.Flex` creation fails with "Out of host capacity" at busy
times. **Mitigation** (community-standard, not Oracle-guaranteed): try a
less-popular region at signup, try at different times of day, or retry
in a loop. doc §2 of the runbook below gives region advice.

### Idle-instance reclamation
Same source as above. Oracle reclaims (stops) an Always Free VM/bare-metal
instance if, **over any 7-day period, all of**: 95th-percentile CPU
utilization < 20%, network utilization < 20%, **and** (A1 shapes only)
memory utilization < 20%. A 7-day warning email precedes the stop; a
stopped instance restarts if the shape is still available.
**Documented mitigation**: upgrade the tenancy from the free trial to
**Pay As You Go** — Oracle's own idle-reclamation notice states upgrading
avoids the interruption, and PAYG tenancies keep Always Free resources
free as long as usage stays within the Always Free limits. (One source
raised ambiguity about whether a 2026 policy change affects this for
PAYG accounts too — unresolved in public docs as of this check; §9 below
gives the safe, low-effort way to simply stay above the thresholds
instead, which sidesteps the ambiguity entirely.)

### Reserved public IP
Not covered on the Always Free resources page at all. Oracle's own release
notes say reserved public IPs carry **no additional charge**; several 2023–
2026 community reports describe Always Free tenancies being limited to
**one** reserved public IP (a service limit, not pricing) — confirm your
own quota on the Console's Limits page (manual step, §2 of the runbook).

### Let's Encrypt rate limits + hostname choice
Source: <https://letsencrypt.org/docs/rate-limits/> (fetched 2026-11-27)
and the live Public Suffix List, <https://publicsuffix.org/list/public_suffix_list.dat>
(fetched 2026-11-27, grepped directly — not summarized by a third party).

- **50 certificates per registered domain per 7 days** (refills 1/202min),
  global across all Let's Encrypt accounts that share that registered
  domain. 5 duplicate-identifier-set certs/7 days. Renewals via ARI are
  exempt.
- **"Registered domain" is whatever the Public Suffix List says it is.**
  Real grep of the live PSL:
  - `duckdns.org` **is listed** (PRIVATE DOMAINS section, submitted by
    DuckDNS itself) → **every `<name>.duckdns.org` is its own registered
    domain**, with its own isolated 50-cert/week bucket.
  - `sslip.io` and `nip.io` are **not** in the PSL at all → every
    `<ip>.sslip.io` / `<ip>.nip.io` hostname on Earth shares **one single**
    50-cert/week global bucket with every other user of that service.
- **Recommendation: DuckDNS subdomain** (free, isolated LE bucket, real
  DNS record you control) over `sslip.io` (free but one shared,
  exhaustible global rate-limit bucket — real risk from *other* people's
  traffic, not yours) over a bare IP (no TLS hostname at all). If you
  already own a domain, that is strictly best (your own isolated bucket,
  no third-party dependency) — use a subdomain of it instead of DuckDNS.

**Stable IP vs. stable domain name** (the spec's own question): a
*reserved* public IP is a property of the OCI *instance* — it does not
change even if you stop/start the VM, but idle-reclamation or manual
termination can still take the underlying instance away. A *stable domain
name* (DuckDNS) is a property of DNS — it keeps working **regardless of
which IP it points at**, as long as something updates the DNS record when
the IP changes. Using both — a reserved IP **and** DuckDNS pointed at it
(with the auto-update helper in `bootstrap.sh` as a safety net even then)
— is what this deployment does: `TIBYAN_HOSTNAME` in `.env` is the single
source of truth Caddy requests a certificate for.

---

## §2 — Feasibility: real measurements, not estimates

Measured on this machine against the **real stack** (`scripts/start-local.sh`,
Postgres 16 via Docker, API/worker/agent_api/scanner as real OS processes,
same code this deploy package containerizes), driving a **real** `mode=lab`
audit through the real HTTP API (not a unit test), via `docker stats` /
`Get-Process` / `Get-CimInstance Win32_Process` while it ran.

| Process (real, running) | Measured RSS |
|---|---|
| Postgres 16 (Docker container, idle) | 23.6 MiB (15.52 GiB limit) |
| API (uvicorn, 1 process) | ~15 MiB |
| worker | ~7 MiB |
| agent_api | ~22 MiB |
| scanner poll loop (python, idle) | ~7 MiB |
| **One real capture session** (scanner's Python process + the Playwright Node driver it spawns + the real Chromium process tree it launches, navigating a real page) | **python 29.7 MiB + node 52.8 MiB + Chromium tree 209.2 MiB ≈ 291.7 MiB total** |

The web dev server (Vite) measured here (~58 MiB) does **not** carry over —
production serves a static build through nginx/Caddy instead (≈ a few MiB).

**Conclusion: 2 OCPU / 12 GB is comfortably sufficient.** Even generous
container memory limits for every service (`deploy/oci/docker-compose.oci.yml`:
postgres 768M, api 384M, worker 384M, agent_api 256M, scanner 1024M, web
128M, caddy 128M = **2.97 GB total ceiling**) leave **>9 GB** of headroom
on the 12 GB allowance. **Scan concurrency is set to 1** (one capture
session at a time — the real measured ~292 MB session, plus sandbox
overhead, fits the 1024M scanner limit with real margin; 2 OCPUs is the
tighter constraint for parallel Chromium instances, not RAM).

### linux/arm64 availability — checked against real manifests, not assumed
(Docker Hub API, fetched 2026-11-27/28 — `docker manifest inspect` itself
was unreliable/slow in this sandbox, so the Hub's own tag-images API was
used instead, which reports the same manifest-list architecture data.)

| Image | arm64 (linux) available |
|---|---|
| `postgres:16` | yes |
| `python:3.12-slim-bookworm` | yes |
| `node:22-slim` | yes |
| `caddy:2-alpine` / `caddy:2-builder-alpine` | yes |
| `psycopg[binary]` (PyPI) | yes — real `manylinux_2_28_aarch64` wheels, e.g. `psycopg_binary-3.3.9-cp312-cp312-manylinux_2_27_aarch64.manylinux_2_28_aarch64.whl` |
| `beautifulsoup4` | yes — pure-Python, arch-independent |
| `cryptography` | yes — PyPI has shipped `manylinux*_aarch64` wheels for years (not re-verified live this run after a transient fetch failure; this is a very long-standing, low-risk fact) |

### Real ARM64 + sandbox blocker found, and fixed
Empirically measured (above) by actually launching Playwright's real
`pw.chromium.launch(headless=True, args=_BASE_LAUNCH_ARGS)` call —
**exactly** `apps/scanner/tibyan_scanner/capture/browser_session.py`'s own
two call sites, same args — and inspecting the real spawned process tree
(`Get-CimInstance Win32_Process`, parent-chain walk):

1. **The actually-running binary was `headless_shell.exe`** (Playwright's
   separate `chromium-headless-shell` build, picked automatically whenever
   `headless=True` is passed with no `channel` set — confirmed against
   Playwright's own GitHub issue #33566 on this exact v1.49 behavior
   change), **not** the regular Chromium build.
2. **Verified against Playwright's own CDN** for this project's exact
   pinned Chromium revision (`1148`, from `playwright>=1.49.0,<1.50.0`):
   `chromium-linux-arm64.zip` → real `200 OK` download.
   `chromium-headless-shell-linux-arm64.zip` → real `400 Bad Request`
   (`"GatewayServiceFileDetails Response is not in success state"`) — **it
   does not exist for this revision.** Unmodified, this code would fail to
   even `playwright install chromium` correctly / launch on an Oracle A1
   (ARM64) host.
3. **Separately, the real spawned command line showed `--no-sandbox`** —
   not present in this project's own `_BASE_LAUNCH_ARGS` (confirmed by
   reading the source: it is not there) — because Playwright's
   `chromium_sandbox` launch parameter **defaults to `False`**, and
   neither call site set it. CLAUDE.md and the Dockerfile comments
   correctly state the project itself never *adds* `--no-sandbox` — true —
   but the **effective runtime behavior was sandbox-OFF anyway**, via
   Playwright's own silent default.

**Fix applied** (`apps/scanner/tibyan_scanner/capture/browser_session.py`,
both `pw.chromium.launch(...)` call sites): added `channel="chromium"`
(use the regular, ARM64-available Chromium build, not the
missing-on-arm64 headless-shell) and `chromium_sandbox=True` (stop relying
on a default that was silently insecure). Verified at the
argument-construction level: the real spawned command line no longer
contains `--no-sandbox` after the fix (checked on this x64/Windows dev
box — full end-to-end confirmation that the **sandbox actually engages**
needs to happen once on the real Ubuntu ARM64 host, §11 step 7, since
Linux's sandbox mechanism (user namespaces) and Windows' are different
things entirely). This is a launch-configuration fix only — no gate,
predicate, or domain logic was touched.

**Why Ubuntu 22.04 LTS, not 24.04, for the VM image** (§2 of the runbook):
Ubuntu 24.04 restricts **unprivileged user namespaces** via AppArmor by
default, which is exactly what Chromium's real sandbox needs and what
step 3 above now actually requests. Ubuntu 22.04 does not have this
default restriction, avoiding the whole issue without weakening anything
in this stack. (If you must use 24.04 for another reason, the safe fix
there is installing Chromium's own AppArmor profile — a per-package
allowlist, not disabling the protection — not covered further here since
22.04 is the recommendation.)

---

## §3 — What was built: `deploy/oci/`

| File | Purpose |
|---|---|
| `docker-compose.oci.yml` | Full stack: postgres (internal only, named volume, healthcheck), migrate (one-shot), api, worker, agent_api (internal only), scanner (non-root, `no-new-privileges`), web, caddy. Only 80/443 published. `restart: unless-stopped` + per-service memory/CPU limits everywhere (§2's real numbers). |
| `Caddyfile` | Automatic HTTPS for `$TIBYAN_HOSTNAME`; `/` → `web`, `/api`+`/healthz`+`/readyz` → `api` directly (unbuffered, SSE-safe — the audit `/stream` endpoint is real SSE); security headers (HSTS, nosniff, frame-deny, referrer-policy, permissions-policy); `request_body max_size 2MB`; edge rate limiting via the `caddy-ratelimit` plugin (20 req/min on `POST /api/v1/audits`, 120 req/min general `/api/*`) — **defense in depth**: the app's own `TIBYAN_RATE_LIMIT_MAX_REQUESTS`/`_WINDOW_SECONDS` (unchanged, already real and verified in DEPLOY-2) is still the primary enforcement. |
| `Dockerfile.caddy` | Builds Caddy + `caddy-ratelimit` via `xcaddy` (pure Go, cross-builds arm64 cleanly — vanilla `caddy:2-alpine` has no rate-limit module). |
| `.env.example` | Placeholders only — never real values. |
| `bootstrap.sh` | ONE command, idempotent: apt + unattended-upgrades, Docker CE + Compose plugin, ufw (22/80/443 only), SSH key-only + fail2ban, logrotate, build+migrate+start the stack, `tibyan.service` systemd unit (reboot survival), optional DuckDNS auto-updater, `tibyan-backup.timer` (daily, 03:30 UTC). |
| `backup.sh` / `restore.sh` | Daily `pg_dump` (gzip, 7-day retention, local bind-mounted dir) / interactive, confirmed restore. |
| `update.sh` | Redeploy: build → migrate → up → health-gate `/healthz` (120s) → automatic rollback to the previous images (re-tagged before the build) on gate failure. |

**Security invariants preserved** (all verified, not assumed): Postgres and
`agent_api` have no `ports:` mapping and no route through Caddy at all —
only reachable on the `internal` Docker network. Scanner runs as the
pre-existing non-root `tibyan` user (unchanged Dockerfile), `no-new-
privileges:true`, and never touches Postgres directly (unchanged:
`/agent/v1` only, `.importlinter#scanner-never-imports-api`). `--no-
sandbox` is not and was never added anywhere in this repo (and, per §2,
the previously-silent effective default is now also closed). Keys live
only in the VM's `.env` (`chmod 600`, git-ignored, never baked into an
image layer — identical discipline to `deploy/.env.deploy`). Lab fixtures
(`deploy/lab_site_server.py`, `deploy/seed_lab_domains.py`) ship unchanged
and the footer's "demo environment" label (DEPLOY-2) is untouched.

### Why the frontend is NOT on Vercel
The spec requires same-origin `/api` with SSE (the audit `/stream`
endpoint) and no CORS. Vercel would mean the SPA and the API are on two
different origins, which means either (a) real CORS configuration for
every request including the SSE stream (extra attack surface, extra
moving parts, and SSE through a third-party edge network is its own can
of worms around buffering/timeouts), or (b) a second reverse proxy on
Vercel's side just to fake same-origin — at which point Vercel adds
nothing this VM's own Caddy doesn't already do, for a service that is a
single low-traffic site anyway. Serving the static build from the same VM
behind Caddy (unchanged `apps/web/Dockerfile`, already built this way in
DEPLOY-1) is strictly simpler and was reused rather than rebuilt.

---

## §4 — Package

```bash
cd /path/to/project
git archive --format=tar HEAD -- deploy apps packages lab tools pyproject.toml uv.lock package.json package-lock.json tsconfig.base.json | gzip -9 > /tmp/tibyan-oci.tar.gz
sha256sum /tmp/tibyan-oci.tar.gz > /tmp/tibyan-oci.tar.gz.sha256
```

(Verified: this exact command, run for real against this repo's HEAD after
the commit above, produced a 925 KB tarball containing `deploy/oci/*` —
checksum and size will differ for you, that is expected, it depends on
your own HEAD.)

(`git archive` only includes tracked, committed files — this will not
accidentally include `.env`, `.env.local`, or anything else already
git-ignored. Run this **after** committing the `browser_session.py` fix
and the new `deploy/oci/` files, step done as part of this task.)

`scp` to the VM (after step 6 of the runbook below gives you its IP):

```bash
scp /tmp/tibyan-oci.tar.gz /tmp/tibyan-oci.tar.gz.sha256 ubuntu@<VM_PUBLIC_IP>:~/
ssh ubuntu@<VM_PUBLIC_IP> 'sha256sum -c tibyan-oci.tar.gz.sha256 && mkdir -p tibyan && tar -xzf tibyan-oci.tar.gz -C tibyan'
```

ARM64 images are **built on the VM itself** by `bootstrap.sh` (step 6 of
the script) — this keeps the pipeline reproducible without needing a
separate cross-build/registry step, matching DEPLOY-1's existing
Dockerfiles (no change needed there).

`gitleaks`: run before every commit from this task —
`gitleaks detect --source . --no-git -v` over `deploy/oci/` specifically
reports **0 findings** (every secret-shaped value in every file there is
an empty placeholder or a `${VAR:?...}` reference, never a literal).

---

## §5 — Numbered manual steps (yours to run — nothing here was done for you)

1. **Create the Oracle account.** <https://www.oracle.com/cloud/free/> →
   Start for free. Requires a real identity/card verification (Oracle's
   own sign-up, not optional — this is the point where this task's "no
   payment details entered by the assistant" rule applies: you do this,
   not me). Choose a **Home Region** carefully — it cannot be changed
   later; pick one near you that commonly has A1 capacity (community
   reports as of 2026 suggest smaller/less popular regions have better A1
   availability than e.g. us-ashburn-1 — try your actual nearest region
   first, fall back to a secondary one on "out of capacity").

2. **Create the Ubuntu ARM VM.**
   Compute → Instances → Create instance.
   - Image: **Canonical Ubuntu 22.04** (Minimal, if offered) — **not**
     24.04 (§2's AppArmor/sandbox reasoning).
   - Shape: Change shape → Ampere → **VM.Standard.A1.Flex** → 2 OCPU / 12
     GB (the full Always Free allowance, one instance).
   - Boot volume: 50 GB (default is fine, inside the 200 GB free total).
   - Add your SSH public key (or let Oracle generate a pair and download
     the private key — keep it safe, `chmod 400`).
   - If creation fails with "Out of host capacity": retry, try a
     different availability domain in the same region, or try again at a
     different time of day.

3. **Open ports 80/443 in the OCI security list** (this is separate from,
   and in addition to, the VM's own `ufw` — both must allow it).
   Networking → Virtual Cloud Networks → (your VCN) → Security Lists →
   Default Security List → Add Ingress Rules:
   - Source CIDR `0.0.0.0/0`, IP Protocol TCP, Destination Port 80
   - Source CIDR `0.0.0.0/0`, IP Protocol TCP, Destination Port 443
   - (port 22 should already be open from VM creation — confirm it is,
     restricting to your own IP/CIDR if you want tighter SSH exposure.)

4. **Reserve the public IP.** Networking → IP Management → Reserved Public
   IPs → Create Reserved Public IP, then Compute → Instances → (your
   instance) → attached VNIC → Edit (on the public IP) → assign the
   reserved IP (replaces the ephemeral one). If you hit a service-limit
   error, your tenancy's Always Free quota for this is already in use
   (check Limits, Quotas and Usage in the Console) — a DuckDNS-only setup
   (step 9's auto-updater) still works without one, just with one more
   moving part.

5. **Create the DuckDNS hostname.** <https://www.duckdns.org> → sign in
   (GitHub/Google/etc.) → add a subdomain (e.g. `tibyan-yourname`) →
   point it at your VM's public IP (the reserved one from step 4, or the
   ephemeral one if you skipped that) → copy your DuckDNS **token** (you
   will put this and the full hostname — `tibyan-yourname.duckdns.org` —
   into `deploy/oci/.env` in step 8).

6. **scp the tarball** — see §4 above for the exact command, once you
   have the VM's public IP from step 2/4.

7. **Run ONE bootstrap command:**
   ```bash
   ssh ubuntu@<VM_PUBLIC_IP>
   cd ~/tibyan/deploy/oci
   cp .env.example .env && nano .env   # fill in real values — step 8
   chmod 600 .env
   ./bootstrap.sh
   ```

8. **Put the keys in `.env` safely.** `cp .env.example .env` then edit it
   directly on the VM (`nano`/`vim` over SSH) — never paste real secrets
   into a chat, a committed file, or anywhere `git add` could reach. Set
   at minimum: `TIBYAN_HOSTNAME`, `TIBYAN_DB_PASSWORD` (generate with
   `openssl rand -hex 24`), `TIBYAN_SECRET_KEY` (same command), and at
   least one real LLM key (`GEMINI_API_KEY` recommended first, per
   CLAUDE.md's provider priority). `chmod 600 .env` (bootstrap.sh also
   does this). If you added the optional DuckDNS auto-updater, also set
   `DUCKDNS_TOKEN=` in `.env`.

9. **Idle-reclamation mitigation** (§1): either (a) upgrade the tenancy
   from Trial to **Pay As You Go** (Billing → Upgrade and Manage
   Payment) — the documented way to stop the reclamation check entirely
   while staying free within the Always Free limits — or (b) do nothing
   and rely on the stack's own real background load to naturally stay
   above the 20% thresholds (the scanner's poll loop, Caddy, and Postgres
   all run continuously; one real audit every few hours already produces
   real, non-idle CPU/network ticks). (a) is the Oracle-documented
   guarantee; (b) is free but not contractually guaranteed by Oracle.

10. **Cost table.**

    | Item | Cost |
    |---|---|
    | VM.Standard.A1.Flex, 2 OCPU/12GB, 50GB boot | $0 (Always Free, within the 1,500 OCPU-hr/9,000 GB-hr monthly allowance for continuous use) |
    | Reserved public IP | $0 (no charge per Oracle's own release notes; counts against a small Always Free quota) |
    | Outbound data (10 TB/mo free) | $0 unless you somehow exceed 10 TB/month (not realistic for this workload) |
    | DuckDNS | $0 |
    | Let's Encrypt certificates | $0 |
    | **Anything beyond the above** (a second A1 instance beyond the 2 OCPU/12GB total, extra reserved IPs beyond your quota, egress beyond 10TB, upgrading to a paid compute shape) | Charged at standard OCI PAYG rates |

    **Avoid surprise charges:** Billing & Cost Management → Budgets →
    Create Budget → set a **$1** threshold with an email alert. This
    catches any accidental paid-resource creation immediately, Always
    Free usage itself should never trigger it.

11. **Post-deploy verification checklist** (run these yourself after
    `bootstrap.sh` finishes and DNS has propagated):
    - `curl -fsS https://$TIBYAN_HOSTNAME/healthz` → `{"status":"ok"}`
      over real HTTPS, valid Let's Encrypt cert (check in a browser too).
    - Submit **one real lab audit** through the **public URL** (same
      `POST /api/v1/audits` shape used to validate this package locally,
      §2) and confirm it reaches a terminal status and `/report` renders.
    - **Reboot test**: `sudo reboot`, wait ~2 min, re-run the `/healthz`
      check — `tibyan.service` should have brought everything back with
      no manual intervention.
    - **Stack restart test**: `docker compose -f docker-compose.oci.yml
      --env-file .env restart` then re-check `/healthz`.
    - **Backup+restore test**: `sudo systemctl start tibyan-backup.service`,
      confirm a new file lands in `/opt/tibyan/backups/`, then (on a
      disposable test DB state, or right after a fresh install) run
      `./restore.sh <that file>` and confirm the audit you created above
      is still queryable afterward.
    - **Key-leak grep**: `grep -rE "AIza|sk-|xai-" deploy/oci/ .env 2>/dev/null`
      should only ever match this doc's own prose (if any) or the literal
      variable **names** — never a real key — and
      `docker compose logs | grep -iE "api[_-]?key"` should show no raw
      key values either.
    - **ARM64 Chromium sandbox check**: `docker compose exec scanner ps
      aux | grep chrome` — the real Chromium command line should **not**
      contain `--no-sandbox` (§2's fix); additionally,
      `docker compose exec scanner cat /proc/1/status | grep NStgid` and
      confirming a non-trivial PID namespace depth for the Chromium child
      is a good second signal the sandbox's user-namespace is active.

12. **Rollback and disaster recovery.**
    - Bad deploy: `./update.sh` already auto-rolls-back on a failed health
      gate; to roll back manually, `docker compose -f docker-compose.oci.yml
      --env-file .env down && docker tag tibyan-oci-<svc>:tibyan-oci-rollback
      tibyan-oci-<svc>:latest` for each service, then `up -d`.
    - Full VM loss: create a new VM (steps 2–4 again, same reserved IP if
      it survived, or update DuckDNS to the new IP), re-run steps 6–8,
      then `./restore.sh <latest backup from your own off-VM copy>` —
      **copy `/opt/tibyan/backups/*.sql.gz` off the VM periodically**
      (e.g. `scp` to your own machine) since a lost VM also loses its own
      local backup directory otherwise.
    - Corrupted DB only (VM fine): `./restore.sh <backup file>` directly.

---

## §6 — Readiness assessment

**Ready to deploy**, pending only the manual OCI-account/VM steps above
(§5). No code-level ARM64 blocker remains unresolved: the one real
blocker found (headless-shell missing on arm64 + silently-disabled
sandbox, §2) has a verified, applied, minimal fix. Resource budget has
>3x headroom on real measurements. All deploy artifacts are built,
validated (`docker compose config`, Caddyfile syntax checked against
official docs), and gitleaks-clean.
