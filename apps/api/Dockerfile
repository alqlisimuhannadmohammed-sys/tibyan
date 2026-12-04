# DEPLOY-1 — real production image for api / worker / agent_api / migrator.
# One image, four roles (selected by $ROLE at `docker run`/compose time) —
# all three Python processes import the same `tibyan` package and share the
# same dependency set, so a second image would only duplicate the same
# `pip install` layer. Non-root (HF/most container platforms refuse to run
# as root cleanly; CLAUDE.md also bans weakening this). Pinned base image
# digest-free but version-pinned tag (python:3.12-slim), pinned pip deps
# come from apps/api/pyproject.toml + uv.lock already in this repo.
FROM python:3.12-slim

# non-interactive apt, no cached index left in the image
ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1 PYTHONUTF8=1

# postgresql-client: only for the migrator role's `pg_isready` startup wait
# (no code here talks to Postgres except through psycopg already in the
# Python deps — this is just the wait-loop's own readiness probe).
RUN apt-get update && apt-get install -y --no-install-recommends \
      postgresql-client \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m -u 1000 -s /bin/bash tibyan
WORKDIR /srv/tibyan

COPY pyproject.toml ./
COPY apps/api ./apps/api
COPY apps/renderer ./apps/renderer
COPY packages/tibyan-common ./packages/tibyan-common
COPY packages/schemas ./packages/schemas
COPY tools/authorize_domain.py tools/register_scan_node.py ./tools/
COPY deploy/seed_lab_domains.py ./deploy/seed_lab_domains.py
COPY lab ./lab

RUN pip install --no-cache-dir \
      ./packages/tibyan-common \
      ./packages/schemas \
      ./apps/renderer \
      ./apps/api \
      ./lab

RUN chown -R tibyan:tibyan /srv/tibyan
USER tibyan
ENV HOME=/home/tibyan PATH=/home/tibyan/.local/bin:$PATH

COPY --chown=tibyan:tibyan deploy/entrypoint_api.sh /srv/tibyan/entrypoint_api.sh

EXPOSE 8000 8100

ENTRYPOINT ["/bin/bash", "/srv/tibyan/entrypoint_api.sh"]
