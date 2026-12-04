#!/usr/bin/env bash
# DEPLOY-OCI — one-command redeploy: build the new images, run migrations,
# bring the new stack up, health-gate it for up to 2 minutes, and roll back
# to the previous images automatically if the gate fails. Run from
# deploy/oci/ on the VM, after a fresh tarball has been extracted over the
# previous checkout (or after `git pull` if the VM has its own git clone).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

COMPOSE=(docker compose -f docker-compose.oci.yml --env-file .env)
HEALTH_URL="https://${TIBYAN_HOSTNAME:?TIBYAN_HOSTNAME not set — source .env first: set -a; source .env; set +a}/healthz"
GATE_TIMEOUT_S=120
ROLLBACK_TAG="tibyan-oci-rollback"

echo "update.sh: tagging current images as $ROLLBACK_TAG (rollback point)..."
for svc in api worker agent_api scanner web; do
  img="$(docker compose -f docker-compose.oci.yml --env-file .env images -q "$svc" 2>/dev/null || true)"
  if [ -n "$img" ]; then
    docker tag "$img" "tibyan-oci-${svc}:${ROLLBACK_TAG}" || true
  fi
done

echo "update.sh: building new images..."
"${COMPOSE[@]}" build

echo "update.sh: running migrations (migrate is a one-shot service)..."
"${COMPOSE[@]}" run --rm migrate

echo "update.sh: starting the new stack..."
"${COMPOSE[@]}" up -d

echo "update.sh: health-gating for up to ${GATE_TIMEOUT_S}s at $HEALTH_URL ..."
deadline=$((SECONDS + GATE_TIMEOUT_S))
ok=0
while [ $SECONDS -lt $deadline ]; do
  if curl -fsS --max-time 5 "$HEALTH_URL" | grep -q '"status":"ok"'; then
    ok=1
    break
  fi
  sleep 3
done

if [ "$ok" = "1" ]; then
  echo "update.sh: health gate PASSED. Deployment complete."
  exit 0
fi

echo "update.sh: health gate FAILED after ${GATE_TIMEOUT_S}s — rolling back." >&2
"${COMPOSE[@]}" down
for svc in api worker agent_api scanner web; do
  if docker image inspect "tibyan-oci-${svc}:${ROLLBACK_TAG}" >/dev/null 2>&1; then
    docker tag "tibyan-oci-${svc}:${ROLLBACK_TAG}" "tibyan-oci-${svc}:latest" || true
  fi
done
"${COMPOSE[@]}" up -d
echo "update.sh: rolled back to the previous images. Investigate logs with:" >&2
echo "  docker compose -f docker-compose.oci.yml --env-file .env logs --tail=200" >&2
exit 1
