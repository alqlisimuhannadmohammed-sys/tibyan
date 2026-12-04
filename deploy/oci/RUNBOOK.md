# RUNBOOK — Tibyan on Oracle Cloud Always Free (copy-paste order)

One page, numbered, for you. Everything here was pre-flight-validated
locally (DEPLOY-OCI-2); nothing here touches your cloud account for you.
Full detail/rationale: `doc/DEPLOY-OCI.md`. Run steps 1–3 in this exact
order so the final URL is known before you create the VM.

## 1. Create the DuckDNS name FIRST

1. <https://www.duckdns.org> -> sign in -> add subdomain, e.g. `tibyan-yourname`.
2. Leave the IP field blank for now (you'll point it at the VM in step 4).
3. Copy your **token** (top of the DuckDNS page) — you'll need it in step 3.

Your final URL is now fixed: `https://tibyan-yourname.duckdns.org`.

## 2. Create the Oracle VM (manual, Console)

Compute -> Instances -> Create instance:
- Image: **Canonical Ubuntu 22.04** (NOT 24.04 — AppArmor/sandbox reasons, doc/DEPLOY-OCI.md §2).
- Shape: Ampere -> `VM.Standard.A1.Flex` -> 2 OCPU / 12 GB.
- Boot volume: 50 GB.
- Add your SSH public key.
- Networking -> VCN -> Security Lists -> Default Security List -> Add Ingress: TCP 80 and TCP 443 from `0.0.0.0/0`.
- (Optional but recommended) Networking -> Reserved Public IPs -> create one, attach it to this instance's VNIC.
- Point DuckDNS at the instance's public IP: `https://www.duckdns.org/update?domains=tibyan-yourname&token=<token>&ip=<VM_PUBLIC_IP>` (or re-use the website form).

## 3. Fill in `.env` (names only — real values typed on the VM, never in chat)

On your machine, before packaging, just confirm these names exist in
`deploy/oci/.env.example` (they do). On the **VM**, after extracting the
tarball (step 5), run:
```bash
cd ~/tibyan/deploy/oci
cp .env.example .env
nano .env   # fill in real values (see list below), then save
chmod 600 .env
```
Values to set in `.env`:
- `TIBYAN_HOSTNAME=tibyan-yourname.duckdns.org`
- `TIBYAN_DB_PASSWORD=` (generate: `openssl rand -hex 24`)
- `TIBYAN_SECRET_KEY=` (generate: `openssl rand -hex 24`)
- At least one real LLM key: `GEMINI_API_KEY=` (recommended first per CLAUDE.md priority), or `DEEPSEEK_API_KEY=`/`XAI_API_KEY=`/`GROQ_API_KEY=`
- `DUCKDNS_TOKEN=` (optional, only if you want the auto-updater cron job as a safety net)

## 4. Package + ship the tarball (run on YOUR machine, from repo root)

```bash
./deploy/oci/package.sh
# prints: deploy path + sha256 checksum — copy the checksum shown
```
Then, once the VM's public IP is known (step 2):
```bash
scp tibyan-oci.tar.gz tibyan-oci.tar.gz.sha256 ubuntu@<VM_PUBLIC_IP>:~/
ssh ubuntu@<VM_PUBLIC_IP> 'sha256sum -c tibyan-oci.tar.gz.sha256 && mkdir -p tibyan && tar -xzf tibyan-oci.tar.gz -C tibyan'
```
The `sha256sum -c` must print `tibyan-oci.tar.gz: OK` before you continue —
if it doesn't, re-scp, don't proceed on a corrupted transfer.

## 5. ONE bootstrap command (on the VM)

```bash
ssh ubuntu@<VM_PUBLIC_IP>
cd ~/tibyan/deploy/oci
# (.env already created + filled in step 3 — confirm chmod 600 .env)
./bootstrap.sh
```
This installs Docker, ufw (22/80/443 only), SSH hardening, fail2ban,
builds+migrates+starts the full stack, installs `tibyan.service` (reboot
survival) and the daily backup timer. Takes several minutes (ARM64 image
builds, including Playwright/Chromium).

## 6. Verify the real deployment

```bash
./deploy/oci/verify-remote.sh https://tibyan-yourname.duckdns.org
```
Run this from YOUR machine (or the VM itself). All checks must print PASS;
investigate any FAIL before considering the deployment done.

## 7. Reboot test

```bash
ssh ubuntu@<VM_PUBLIC_IP> 'sudo reboot'
# wait ~2 minutes, then from your machine:
./deploy/oci/verify-remote.sh https://tibyan-yourname.duckdns.org
```
`tibyan.service` should have brought the whole stack back with no manual
intervention — if `/healthz` fails here, this is the one thing this
pre-flight task could NOT verify locally (needs the real VM's systemd).

## 8. Redeploy (after a code change, new tarball already on the VM)

```bash
ssh ubuntu@<VM_PUBLIC_IP>
cd ~/tibyan/deploy/oci
./update.sh
```
Builds new images, migrates, health-gates `/healthz` for up to 120s, and
**automatically rolls back** to the previous images if the gate fails.

## 9. Roll back manually (if you ever need to, outside `update.sh`)

```bash
cd ~/tibyan/deploy/oci
docker compose -f docker-compose.oci.yml --env-file .env down
for svc in api worker agent_api scanner web; do
  docker tag "tibyan-oci-${svc}:tibyan-oci-rollback" "tibyan-oci-${svc}:latest" 2>/dev/null || true
done
docker compose -f docker-compose.oci.yml --env-file .env up -d
```

## 10. Idle-reclamation mitigation (doc/DEPLOY-OCI.md §1/§9)

Oracle can reclaim an Always Free VM if, over any 7-day window, CPU,
network, **and** memory utilization all stay under 20%. Two options:
- **(a) Documented fix**: Billing -> Upgrade and Manage Payment -> move
  the tenancy from Trial to Pay As You Go (stays free within Always Free
  limits; Oracle's own notice says this stops the reclamation check).
- **(b) No-cost fallback**: do nothing — this stack's own background load
  (scanner poll loop, Caddy, Postgres, the daily backup timer) already
  produces continuous non-zero CPU/network ticks, which in practice keeps
  utilization above the 20% floor. Not an Oracle-guaranteed outcome, just
  a real mitigating factor already running by default.
