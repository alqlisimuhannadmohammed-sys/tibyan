#!/usr/bin/env bash
# DEPLOY-OCI — daily pg_dump backup, 7-day retention, to a local volume
# (not the Postgres data volume itself — a separate directory so restoring
# never requires touching a live data dir). Run by the systemd timer
# bootstrap.sh installs (tibyan-backup.timer), or by hand any time.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

BACKUP_DIR="${TIBYAN_BACKUP_DIR:-/opt/tibyan/backups}"
RETENTION_DAYS="${TIBYAN_BACKUP_RETENTION_DAYS:-7}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT="$BACKUP_DIR/tibyan-$STAMP.sql.gz"

mkdir -p "$BACKUP_DIR"
echo "backup.sh: dumping postgres -> $OUT"
docker compose -f docker-compose.oci.yml --env-file .env exec -T postgres \
  pg_dump -U tibyan -d tibyan --no-owner --no-privileges \
  | gzip -9 > "$OUT.partial"
mv "$OUT.partial" "$OUT"
echo "backup.sh: wrote $(du -h "$OUT" | cut -f1) to $OUT"

echo "backup.sh: pruning backups older than ${RETENTION_DAYS} days"
find "$BACKUP_DIR" -name 'tibyan-*.sql.gz' -mtime "+${RETENTION_DAYS}" -print -delete

echo "backup.sh: current backups:"
ls -lh "$BACKUP_DIR" | tail -n +2
