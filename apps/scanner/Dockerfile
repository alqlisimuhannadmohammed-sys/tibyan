# DEPLOY-1 — real production image for the scanner node: real headless
# Chromium via Playwright, REAL sandbox (CLAUDE.md/doc/DEPLOY.md: `--no-
# sandbox` is permanently banned in production — never added here, in
# apps/scanner/tibyan_scanner/capture/browser_session.py, or anywhere
# else). Also carries apps/api (only for the one-shot, idempotent scan-node
# registration step, `tools/register_scan_node.py` — same tool/DB access
# pattern scripts/start-local.sh already uses) and the lab package (for
# deploy/lab_site_server.py, which serves this deployment's own *.lab
# fixtures so Step 3's acceptance audit never reaches the real internet).
# Pinned to `-bookworm` (Debian 12), NOT the current `python:3.12-slim`
# default (now Debian 13 "trixie"): verified empirically — `playwright
# install-deps chromium` (Playwright 1.49.x, this repo's pinned version)
# fails hard on trixie because its hardcoded font-package list still names
# `ttf-unifont`/`ttf-ubuntu-font-family`, both renamed/removed in trixie
# (`fonts-unifont` replaces the former; the latter has no trixie
# replacement at all) — real local build hit `apt-get` exit code 100.
# bookworm still carries both original package names, matching what this
# pinned Playwright version actually expects.
FROM python:3.12-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1 PYTHONUTF8=1

# Chromium's real sandbox needs user namespaces + the usual desktop-ish
# shared libs Playwright's `--with-deps` installs; `python3-dev`/`build-
# essential` are NOT installed (nothing here compiles anything at runtime —
# this is not a "chromium needs a compiler" dependency, and keeping that off
# keeps the image smaller and the attack surface lower).
RUN useradd -m -u 1000 -s /bin/bash tibyan
WORKDIR /srv/tibyan

COPY pyproject.toml ./
COPY apps/scanner ./apps/scanner
COPY apps/api ./apps/api
COPY apps/renderer ./apps/renderer
COPY packages/tibyan-common ./packages/tibyan-common
COPY packages/schemas ./packages/schemas
COPY lab ./lab
COPY tools/register_scan_node.py ./tools/register_scan_node.py
COPY deploy/lab_site_server.py ./deploy/lab_site_server.py

# apps/api declares a real (non-PyPI, workspace-only) dependency on
# tibyan-renderer — must be installed alongside it even though this image
# never calls into tibyan_renderer itself (only tibyan.agent_api.nodes).
RUN pip install --no-cache-dir \
      ./packages/tibyan-common \
      ./packages/schemas \
      ./apps/renderer \
      ./apps/api \
      ./apps/scanner \
      ./lab

# Chromium's own OS-level deps installed as root (apt), the BROWSER BINARY
# itself installed afterwards as the unprivileged `tibyan` user so its
# sandbox setuid/user-namespace path matches the user that will actually
# launch it (installing as root then running as a different UID is the
# documented footgun that silently breaks the Chromium sandbox).
RUN python -m playwright install-deps chromium

RUN chown -R tibyan:tibyan /srv/tibyan /home/tibyan
USER tibyan
ENV HOME=/home/tibyan PATH=/home/tibyan/.local/bin:$PATH

RUN python -m playwright install chromium

COPY --chown=tibyan:tibyan deploy/entrypoint_scanner.sh /srv/tibyan/entrypoint_scanner.sh

ENTRYPOINT ["/bin/bash", "/srv/tibyan/entrypoint_scanner.sh"]
