#!/usr/bin/env bash
# DEPLOY-1 — single entrypoint for the api image, role selected by $ROLE
# (set per-service in deploy/docker-compose.prod.yml): migrate | api | worker
# | agent_api. No `set -e`: same "fail loud, keep going where it's safe"
# style as scripts/start-local.sh for the wait loop below, but migrate/api/
# worker/agent_api themselves DO exit non-zero on real failure (the
# container orchestrator restarts them — intentional, unlike the local
# dev script).
set -u
cd /srv/tibyan

ROLE="${ROLE:?Set ROLE=migrate|api|worker|agent_api}"

# --- wait for Postgres (the migrate role is always first in the compose
# dependency graph, but a plain TCP wait here makes this entrypoint correct
# even if someone runs it standalone, outside that compose file). ---
wait_for_postgres() {
  local host="${PGHOST:-postgres}" port="${PGPORT:-5432}"
  echo "entrypoint_api: waiting for postgres at ${host}:${port} ..."
  for _ in $(seq 1 60); do
    if pg_isready -h "$host" -p "$port" >/dev/null 2>&1; then
      echo "entrypoint_api: postgres is ready."
      return 0
    fi
    sleep 2
  done
  echo "entrypoint_api: postgres never became ready — continuing anyway (will fail loudly below if still down)." >&2
}

case "$ROLE" in
  migrate)
    wait_for_postgres
    echo "entrypoint_api: running alembic migrations (upgrade head) ..."
    (cd apps/api && TIBYAN_MIGRATE_DATABASE_URL="${TIBYAN_MIGRATE_DATABASE_URL:-$DATABASE_SYNC_URL}" \
      python -m alembic -c alembic.ini upgrade head)
    status=$?
    if [ $status -ne 0 ]; then
      echo "entrypoint_api: alembic migration FAILED (exit $status)." >&2
      exit $status
    fi
    echo "entrypoint_api: seeding *.lab fixture authorized_domains (idempotent) ..."
    DATABASE_URL="${DATABASE_URL:-$DATABASE_SYNC_URL}" python deploy/seed_lab_domains.py
    exit $?
    ;;
  api)
    wait_for_postgres
    exec python -m uvicorn tibyan.public_api.entrypoint:create_asgi_app --factory \
      --host 0.0.0.0 --port "${TIBYAN_API_PORT:-8000}"
    ;;
  worker)
    wait_for_postgres
    exec python -m tibyan.worker
    ;;
  agent_api)
    wait_for_postgres
    exec python -m tibyan.agent_api
    ;;
  *)
    echo "entrypoint_api: unknown ROLE=$ROLE (expected migrate|api|worker|agent_api)" >&2
    exit 1
    ;;
esac
