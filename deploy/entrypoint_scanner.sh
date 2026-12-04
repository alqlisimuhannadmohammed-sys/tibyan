#!/usr/bin/env bash
# DEPLOY-1 — scanner container entrypoint: (1) start this deployment's own
# *.lab fixture HTTP server in the background, (2) register this node
# (idempotent — same tool scripts/start-local.sh calls), (3) run the real
# scanner poll loop in the foreground. No `--no-sandbox` anywhere here.
set -u
cd /srv/tibyan

echo "entrypoint_scanner: starting *.lab fixture site server on ${TIBYAN_LAB_HTTP_HOST:-127.0.0.1}:${TIBYAN_LAB_HTTP_PORT:-8700} ..."
python deploy/lab_site_server.py &
LAB_SITE_PID=$!
sleep 1
if ! kill -0 "$LAB_SITE_PID" 2>/dev/null; then
  echo "entrypoint_scanner: lab site server failed to start." >&2
  exit 1
fi

echo "entrypoint_scanner: waiting for agent_api at ${TIBYAN_AGENT_API_BASE_URL:-(unset)} ..."
for _ in $(seq 1 60); do
  if python - <<'PY'
import os, sys, urllib.request
url = os.environ.get("TIBYAN_AGENT_API_BASE_URL", "")
if not url:
    sys.exit(1)
try:
    urllib.request.urlopen(url, timeout=2)
except Exception:
    sys.exit(1)
sys.exit(0)
PY
  then
    echo "entrypoint_scanner: agent_api reachable."
    break
  fi
  sleep 2
done

echo "entrypoint_scanner: registering scan node (idempotent) ..."
python tools/register_scan_node.py
status=$?
if [ $status -ne 0 ]; then
  echo "entrypoint_scanner: node registration FAILED (exit $status) — continuing to retry via the scanner loop's own startup is not safe, exiting." >&2
  kill "$LAB_SITE_PID" 2>/dev/null
  exit $status
fi

echo "entrypoint_scanner: starting real scanner poll loop ..."
exec python -m tibyan_scanner
