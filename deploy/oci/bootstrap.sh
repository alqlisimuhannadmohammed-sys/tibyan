#!/usr/bin/env bash
# DEPLOY-OCI — ONE bootstrap command for a fresh Oracle Cloud Always Free
# Ampere A1 (ARM64) Ubuntu 22.04 LTS instance. Run once, as a user with
# sudo, from the directory the deploy tarball was extracted into (so
# `deploy/oci/` is a sibling of this script's own parent — this script
# lives IN deploy/oci/, run it from there: `cd deploy/oci && ./bootstrap.sh`).
#
# Idempotent: every step checks before acting, safe to re-run after a
# partial failure or to pick up a newer tarball (see update.sh for that
# path specifically — this script is for the FIRST run / infra setup only).
#
# What this does NOT do: create the OCI account/VM, open the OCI-side
# security-list ports, reserve the public IP, or create the DuckDNS
# hostname — those are manual, numbered steps in doc/DEPLOY-OCI.md
# (per this task's own rule: never touch the user's cloud account).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

log() { echo -e "\n=== $* ===" ; }

# ---------------------------------------------------------------------
# 0) sanity: must be Ubuntu, must have sudo, must have a real .env
# ---------------------------------------------------------------------
if ! command -v apt-get >/dev/null 2>&1; then
  echo "bootstrap.sh: this script targets Ubuntu (apt-get not found). Aborting." >&2
  exit 1
fi
if [ ! -f .env ]; then
  echo "bootstrap.sh: deploy/oci/.env not found. Copy .env.example to .env and" >&2
  echo "fill in real values FIRST (chmod 600 .env), then re-run this script." >&2
  exit 1
fi
chmod 600 .env || true

# ---------------------------------------------------------------------
# 1) OS packages + unattended-upgrades (security patches apply themselves)
# ---------------------------------------------------------------------
log "1/9 apt update + base packages + unattended-upgrades"
sudo apt-get update -y
sudo apt-get install -y --no-install-recommends \
  ca-certificates curl gnupg ufw fail2ban unattended-upgrades \
  apt-listchanges logrotate cron

sudo dpkg-reconfigure -f noninteractive unattended-upgrades || true
if [ ! -f /etc/apt/apt.conf.d/20auto-upgrades ]; then
  printf 'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n' \
    | sudo tee /etc/apt/apt.conf.d/20auto-upgrades >/dev/null
fi

# ---------------------------------------------------------------------
# 2) Docker Engine + Compose plugin (official Docker apt repo, arm64)
# ---------------------------------------------------------------------
log "2/9 Docker Engine + Compose plugin"
if ! command -v docker >/dev/null 2>&1; then
  sudo install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
    | sudo gpg --batch --yes --dearmor -o /etc/apt/keyrings/docker.gpg
  sudo chmod a+r /etc/apt/keyrings/docker.gpg
  ARCH="$(dpkg --print-architecture)"
  CODENAME="$(. /etc/os-release && echo "$VERSION_CODENAME")"
  echo "deb [arch=${ARCH} signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu ${CODENAME} stable" \
    | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
  sudo apt-get update -y
  sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
else
  echo "bootstrap.sh: docker already installed, skipping."
fi
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER" || true
echo "bootstrap.sh: added $USER to the docker group — log out/in (or 'newgrp docker') for it to take effect in this shell."

# ---------------------------------------------------------------------
# 3) Firewall: 22/80/443 only. ufw + OCI's own security list (set
#    manually, doc/DEPLOY-OCI.md step 3) are BOTH required — ufw alone is
#    not enough on OCI, and vice versa.
# ---------------------------------------------------------------------
log "3/9 ufw: allow only 22 (ssh), 80, 443"
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw --force enable
sudo ufw status verbose

# ---------------------------------------------------------------------
# 4) SSH hardening: key-only auth (never disable the key you're connected
#    with — this only turns OFF password auth, your existing key keeps
#    working) + fail2ban for the sshd jail.
# ---------------------------------------------------------------------
log "4/9 SSH key-only auth + fail2ban"
SSHD_DROPIN=/etc/ssh/sshd_config.d/99-tibyan-hardening.conf
sudo tee "$SSHD_DROPIN" >/dev/null <<'EOF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin prohibit-password
X11Forwarding no
EOF
sudo systemctl reload ssh || sudo systemctl reload sshd || true

sudo tee /etc/fail2ban/jail.d/tibyan-sshd.local >/dev/null <<'EOF'
[sshd]
enabled = true
maxretry = 5
bantime = 1h
findtime = 10m
EOF
sudo systemctl enable --now fail2ban
sudo systemctl restart fail2ban

# ---------------------------------------------------------------------
# 5) Log rotation for Caddy's /data/access.log (compose's json-file
#    driver already rotates each container's own stdout/stderr — see
#    docker-compose.oci.yml's `logging:` block on every service).
# ---------------------------------------------------------------------
log "5/9 logrotate for the Caddy access log"
sudo tee /etc/logrotate.d/tibyan-caddy >/dev/null <<EOF
$(pwd)/caddy-data/access.log {
  weekly
  rotate 4
  compress
  missingok
  notifempty
}
EOF

# ---------------------------------------------------------------------
# 6) Build + start the real stack
# ---------------------------------------------------------------------
log "6/9 docker compose build + up -d (this runs the ARM64 image builds —
     Chromium/Playwright install included, apps/scanner/Dockerfile, see
     doc/DEPLOY-OCI.md §2 for the real measured timings/resource budget)"
set -a; source .env; set +a
sudo docker compose -f docker-compose.oci.yml --env-file .env build
sudo docker compose -f docker-compose.oci.yml --env-file .env run --rm migrate
sudo docker compose -f docker-compose.oci.yml --env-file .env up -d

# ---------------------------------------------------------------------
# 6b) FAIL LOUDLY if the scanner's real Chromium sandbox does not start.
#    DEPLOY-OCI-2: this must never pass silently — a scanner whose
#    sandbox fails to engage (wrong kernel/AppArmor config, missing user-
#    namespace support, etc.) would still "work" in the sense of
#    launching Chromium (Playwright silently falls back), which is
#    exactly the class of bug this deployment fixed once already
#    (doc/DEPLOY-OCI.md §2). This launches a real headless Chromium with
#    the SAME args/flags apps/scanner/tibyan_scanner/capture/
#    browser_session.py itself uses (channel="chromium",
#    chromium_sandbox=True — never --no-sandbox), then inspects the real
#    spawned command line.
# ---------------------------------------------------------------------
log "6b/9 verifying the scanner's real Chromium sandbox actually engages"
echo "Waiting for the scanner container to be running..."
for _ in $(seq 1 30); do
  state="$(sudo docker compose -f docker-compose.oci.yml --env-file .env ps --status running --format '{{.Service}}' 2>/dev/null | grep -c '^scanner$' || true)"
  [ "$state" = "1" ] && break
  sleep 2
done
if [ "$state" != "1" ]; then
  echo "bootstrap.sh: ERROR — the scanner container is not in a running state." >&2
  echo "bootstrap.sh: check 'docker compose -f docker-compose.oci.yml --env-file .env logs scanner' before continuing." >&2
  exit 1
fi

# Single self-contained check (no race against a second `exec`): launch
# the real sandboxed Chromium, inspect its OWN live command line for
# --no-sandbox WHILE it is still running, THEN close it and report.
SANDBOX_CHECK_PY='
import subprocess, sys
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True, channel="chromium", chromium_sandbox=True)
    page = browser.new_page()
    page.goto("about:blank")
    ps = subprocess.run(["ps", "ax", "-o", "args"], capture_output=True, text=True).stdout
    chrome_lines = [ln for ln in ps.splitlines() if "chrom" in ln.lower()]
    if not chrome_lines:
        print("SANDBOX_CHECK_FAIL: no live Chromium process found to inspect")
        sys.exit(1)
    if any("--no-sandbox" in ln for ln in chrome_lines):
        print("SANDBOX_CHECK_FAIL: a live Chromium process has --no-sandbox:")
        for ln in chrome_lines:
            print(ln)
        sys.exit(1)
    page.close()
    browser.close()
print("SANDBOX_CHECK_OK: sandboxed Chromium launched, no --no-sandbox on any live command line")
'
if ! sudo docker compose -f docker-compose.oci.yml --env-file .env exec -T scanner \
     python3 -c "$SANDBOX_CHECK_PY" 2>&1 | tee /tmp/tibyan-sandbox-check.log | grep -q 'SANDBOX_CHECK_OK'; then
  echo "bootstrap.sh: ERROR — the scanner could not launch a real sandboxed Chromium" >&2
  echo "bootstrap.sh: cleanly (see /tmp/tibyan-sandbox-check.log for the real error, printed" >&2
  echo "bootstrap.sh: above). This usually means the host kernel/AppArmor does not allow" >&2
  echo "bootstrap.sh: the unprivileged user namespaces Chromium's real sandbox needs" >&2
  echo "bootstrap.sh: (doc/DEPLOY-OCI.md §2 — use Ubuntu 22.04, not 24.04, for exactly this" >&2
  echo "bootstrap.sh: reason). REFUSING to silently accept an unsandboxed browser — fix the" >&2
  echo "bootstrap.sh: host and re-run bootstrap.sh (idempotent) rather than ignoring this." >&2
  exit 1
fi
echo "bootstrap.sh: confirmed — real Chromium sandbox engaged, no --no-sandbox anywhere."

# ---------------------------------------------------------------------
# 7) systemd unit: belt-and-suspenders reboot survival. Docker's own
#    `restart: unless-stopped` + a Docker daemon enabled at boot (step 2)
#    already bring containers back after a reboot; this unit additionally
#    guarantees `docker compose up -d` is re-run once networking is up,
#    which also re-applies any compose-file changes picked up by update.sh
#    without a human needing to log in after every reboot.
# ---------------------------------------------------------------------
log "7/9 systemd unit: tibyan.service (starts the stack after reboot)"
sudo tee /etc/systemd/system/tibyan.service >/dev/null <<EOF
[Unit]
Description=Tibyan OCI stack
Requires=docker.service
After=docker.service network-online.target
Wants=network-online.target

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=$(pwd)
ExecStart=/usr/bin/docker compose -f docker-compose.oci.yml --env-file .env up -d
ExecStop=/usr/bin/docker compose -f docker-compose.oci.yml --env-file .env down
TimeoutStartSec=300

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable tibyan.service

# ---------------------------------------------------------------------
# 8) DuckDNS update helper (only if TIBYAN_HOSTNAME is a *.duckdns.org
#    name and DUCKDNS_TOKEN is set in .env — harmless no-op otherwise).
#    Mainly useful if the public IP is NOT reserved (doc/DEPLOY-OCI.md
#    §9); with a reserved IP this is a safety net, not load-bearing.
# ---------------------------------------------------------------------
log "8/9 DuckDNS update helper (optional)"
if grep -q 'duckdns.org' .env 2>/dev/null && grep -q '^DUCKDNS_TOKEN=' .env 2>/dev/null \
   && [ -n "$(grep '^DUCKDNS_TOKEN=' .env | cut -d= -f2-)" ]; then
  sudo tee /usr/local/bin/tibyan-duckdns-update.sh >/dev/null <<EOF
#!/usr/bin/env bash
set -a; source "$(pwd)/.env"; set +a
SUBDOMAIN="\${TIBYAN_HOSTNAME%%.duckdns.org}"
curl -fsS "https://www.duckdns.org/update?domains=\${SUBDOMAIN}&token=\${DUCKDNS_TOKEN}&ip=" -o /var/log/tibyan-duckdns.log
EOF
  sudo chmod +x /usr/local/bin/tibyan-duckdns-update.sh
  ( sudo crontab -l 2>/dev/null | grep -v tibyan-duckdns-update ; echo "*/5 * * * * /usr/local/bin/tibyan-duckdns-update.sh" ) | sudo crontab -
  echo "bootstrap.sh: DuckDNS auto-update installed (every 5 min)."
else
  echo "bootstrap.sh: skipped (no DUCKDNS_TOKEN in .env, or not a duckdns.org hostname)."
fi

# ---------------------------------------------------------------------
# 9) Daily backup timer (backup.sh, 7-day retention — see that script)
# ---------------------------------------------------------------------
log "9/9 daily backup systemd timer"
sudo chmod +x backup.sh restore.sh update.sh
sudo tee /etc/systemd/system/tibyan-backup.service >/dev/null <<EOF
[Unit]
Description=Tibyan daily Postgres backup
After=docker.service

[Service]
Type=oneshot
WorkingDirectory=$(pwd)
ExecStart=$(pwd)/backup.sh
EOF
sudo tee /etc/systemd/system/tibyan-backup.timer >/dev/null <<'EOF'
[Unit]
Description=Run tibyan-backup.service daily

[Timer]
OnCalendar=*-*-* 03:30:00
Persistent=true

[Install]
WantedBy=timers.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now tibyan-backup.timer

log "DONE. Verify now:
  curl -fsS http://127.0.0.1/healthz          # inside the VM, before DNS/TLS
  sudo docker compose -f docker-compose.oci.yml --env-file .env ps
  sudo docker compose -f docker-compose.oci.yml --env-file .env logs --tail=50
See doc/DEPLOY-OCI.md §11 for the full post-deploy verification checklist."
