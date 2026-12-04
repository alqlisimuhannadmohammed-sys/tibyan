#!/usr/bin/env bash
# DEPLOY-OCI — restore a backup.sh dump. DESTRUCTIVE: drops and recreates
# the `tibyan` database inside the running `postgres` container before
# loading the dump. Always confirms interactively unless --yes is passed.
#
# Usage: ./restore.sh /opt/tibyan/backups/tibyan-20261128T000000Z.sql.gz [--yes]
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

DUMP="${1:?usage: restore.sh <path-to-dump.sql.gz> [--yes]}"
ASSUME_YES="${2:-}"

[ -f "$DUMP" ] || { echo "restore.sh: $DUMP not found" >&2; exit 1; }

if [ "$ASSUME_YES" != "--yes" ]; then
  read -r -p "This will DROP and recreate the 'tibyan' database from $DUMP. Type 'yes' to continue: " CONFIRM
  [ "$CONFIRM" = "yes" ] || { echo "restore.sh: aborted."; exit 1; }
fi

echo "restore.sh: stopping api/worker/agent_api/scanner (keep postgres up)..."
docker compose -f docker-compose.oci.yml --env-file .env stop api worker agent_api scanner web caddy

echo "restore.sh: dropping + recreating database..."
docker compose -f docker-compose.oci.yml --env-file .env exec -T postgres \
  psql -U tibyan -d postgres -c "DROP DATABASE IF EXISTS tibyan;" \
  -c "CREATE DATABASE tibyan OWNER tibyan;"

echo "restore.sh: loading $DUMP ..."
gunzip -c "$DUMP" | docker compose -f docker-compose.oci.yml --env-file .env exec -T postgres \
  psql -U tibyan -d tibyan

echo "restore.sh: restarting the full stack..."
docker compose -f docker-compose.oci.yml --env-file .env up -d

echo "restore.sh: done. Verify with: curl -fsS https://\$TIBYAN_HOSTNAME/healthz"
