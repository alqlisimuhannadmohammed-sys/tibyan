#!/usr/bin/env bash
# DEPLOY-OCI-2 — one-command REMOTE verifier. Run from ANY machine (your
# laptop, not the VM) against the public URL, after bootstrap.sh has
# finished and DNS has propagated:
#
#   ./deploy/oci/verify-remote.sh https://your-name.duckdns.org
#
# Prints PASS/FAIL per check and exits non-zero if any check fails.
# No secrets of any kind are read, required, or printed by this script —
# every check below uses only the public HTTPS endpoint, the synthetic
# *.lab fixture pattern (deploy/seed_lab_domains.py, already seeded by
# `migrate` on the server), and the deliberately-blocked targets
# (127.0.0.1 / a private IP / a non-authorized public domain) that must
# always be rejected regardless of what real LLM keys are configured.
#
# What this CANNOT verify from a remote client (documented, not faked):
#   - that the TLS cert was actually issued by Let's Encrypt's production
#     CA rather than its staging CA or Caddy's own internal CA (the issuer
#     check below reports the real issuer string either way, and you read
#     it) — a false/self-signed issuer here means DNS/port 80 validation
#     failed on the real VM, not a bug in this script.
#   - systemd/reboot survival, real Let's Encrypt issuance mechanics, and
#     Postgres/agent_api port closure from the OCI-side security list
#     (vs. just this host's ufw) — those need the real VM to actually
#     observe (see doc/DEPLOY-OCI.md RUNBOOK.md's own reboot-test step).
set -u

URL="${1:?usage: verify-remote.sh https://<name>.duckdns.org}"
HOST="$(printf '%s' "$URL" | sed -E 's#^https?://##; s#/.*##; s#:.*##')"

# Portability: GNU `timeout` is not on stock macOS (BSD userland) — fall
# back to Homebrew's `gtimeout`, or a plain (un-timed) run as a last
# resort so the script still completes rather than erroring out on `timeout: command not found`.
if command -v timeout >/dev/null 2>&1; then
  TIMEOUT_BIN="timeout"
elif command -v gtimeout >/dev/null 2>&1; then
  TIMEOUT_BIN="gtimeout"
else
  TIMEOUT_BIN=""
fi
run_with_timeout() {
  local secs="$1"; shift
  if [ -n "$TIMEOUT_BIN" ]; then
    "$TIMEOUT_BIN" "$secs" "$@"
  else
    "$@"
  fi
}

# Portability: BSD grep (stock macOS) has no -P (PCRE). Prefer `grep -P`
# when available; fall back to python3's own Arabic-range check otherwise.
has_arabic_text() {
  local file="$1"
  if printf '' | grep -P '' >/dev/null 2>&1; then
    grep -qP '[\x{0600}-\x{06FF}]' "$file" 2>/dev/null
  elif command -v python3 >/dev/null 2>&1; then
    python3 -c '
import sys
data = open(sys.argv[1], "rb").read().decode("utf-8", "ignore")
sys.exit(0 if any("؀" <= c <= "ۿ" for c in data) else 1)
' "$file"
  else
    grep -qP '[\x{0600}-\x{06FF}]' "$file" 2>/dev/null
  fi
}

PASS=0
FAIL=0
FAILED_CHECKS=()

ok()   { PASS=$((PASS+1)); printf 'PASS  %s\n' "$1"; }
bad()  { FAIL=$((FAIL+1)); FAILED_CHECKS+=("$1"); printf 'FAIL  %s  -- %s\n' "$1" "${2:-}"; }

CURL=(curl -sS --max-time 15)

# -----------------------------------------------------------------------
# 1) TLS certificate: issuer + expiry (real handshake, not just HTTP)
# -----------------------------------------------------------------------
CERT_INFO="$(echo | openssl s_client -connect "${HOST}:443" -servername "$HOST" 2>/dev/null \
  | openssl x509 -noout -issuer -enddate 2>/dev/null)"
if [ -n "$CERT_INFO" ]; then
  ISSUER="$(printf '%s\n' "$CERT_INFO" | grep '^issuer=' | sed 's/^issuer=//')"
  ENDDATE="$(printf '%s\n' "$CERT_INFO" | grep '^notAfter=' | sed 's/^notAfter=//')"
  if printf '%s' "$ISSUER" | grep -qiE "let's encrypt|r3|r10|r11|e5|e6|isrg"; then
    ok "tls_cert_issuer (Let's Encrypt: $ISSUER, expires $ENDDATE)"
  else
    bad "tls_cert_issuer" "issuer='$ISSUER' is not Let's Encrypt (Caddy internal CA / staging? expected for a lab/local run, NOT for the real public VM) — expires $ENDDATE"
  fi
else
  bad "tls_cert_issuer" "could not fetch certificate from ${HOST}:443 (openssl s_client failed)"
fi

# -----------------------------------------------------------------------
# 2) HTTP -> HTTPS redirect
# -----------------------------------------------------------------------
REDIRECT_CODE="$("${CURL[@]}" -o /dev/null -w '%{http_code}' "http://${HOST}/healthz" 2>/dev/null)"
REDIRECT_LOC="$("${CURL[@]}" -I "http://${HOST}/healthz" 2>/dev/null | grep -i '^location:' | tr -d '\r')"
if [ "$REDIRECT_CODE" = "308" ] || [ "$REDIRECT_CODE" = "301" ] || [ "$REDIRECT_CODE" = "302" ]; then
  if printf '%s' "$REDIRECT_LOC" | grep -qi "https://"; then
    ok "http_to_https_redirect ($REDIRECT_CODE -> $REDIRECT_LOC)"
  else
    bad "http_to_https_redirect" "status $REDIRECT_CODE but Location header missing/not https: '$REDIRECT_LOC'"
  fi
else
  bad "http_to_https_redirect" "expected a 3xx from plain HTTP, got $REDIRECT_CODE"
fi

# -----------------------------------------------------------------------
# 3) Security headers (on the real HTTPS response)
# -----------------------------------------------------------------------
HEADERS="$("${CURL[@]}" -D - -o /dev/null "$URL/" 2>/dev/null)"
check_header() {
  if printf '%s' "$HEADERS" | grep -qi "^$1:"; then
    ok "header_present($1)"
  else
    bad "header_present($1)" "missing from response headers"
  fi
}
check_header "Strict-Transport-Security"
check_header "X-Content-Type-Options"
check_header "X-Frame-Options"
check_header "Referrer-Policy"
check_header "Permissions-Policy"
if printf '%s' "$HEADERS" | grep -qi "^Server:"; then
  bad "header_absent(Server)" "Server header leaks implementation (Caddyfile's '-Server' should strip it)"
else
  ok "header_absent(Server)"
fi

# -----------------------------------------------------------------------
# 4) Home page 200 + Arabic content
# -----------------------------------------------------------------------
HOME_CODE="$("${CURL[@]}" -o /tmp/verify-remote-home.$$ -w '%{http_code}' "$URL/" 2>/dev/null)"
if [ "$HOME_CODE" = "200" ]; then
  ok "home_page_200"
  if has_arabic_text /tmp/verify-remote-home.$$; then
    ok "home_page_arabic_content"
  else
    bad "home_page_arabic_content" "no Arabic-range characters found in the response body"
  fi
else
  bad "home_page_200" "got HTTP $HOME_CODE"
  bad "home_page_arabic_content" "skipped (home page did not return 200)"
fi
rm -f /tmp/verify-remote-home.$$

# -----------------------------------------------------------------------
# 5) /healthz, /api/v1/meta
# -----------------------------------------------------------------------
HEALTHZ_BODY="$("${CURL[@]}" "$URL/healthz" 2>/dev/null)"
if printf '%s' "$HEALTHZ_BODY" | grep -q '"status"[[:space:]]*:[[:space:]]*"ok"'; then
  ok "healthz"
else
  bad "healthz" "body was: $HEALTHZ_BODY"
fi

META_CODE="$("${CURL[@]}" -o /tmp/verify-remote-meta.$$ -w '%{http_code}' "$URL/api/v1/meta" 2>/dev/null)"
if [ "$META_CODE" = "200" ]; then
  ok "api_v1_meta"
else
  bad "api_v1_meta" "got HTTP $META_CODE: $(cat /tmp/verify-remote-meta.$$ 2>/dev/null)"
fi
META_BODY_FILE=/tmp/verify-remote-meta.$$

# -----------------------------------------------------------------------
# 6) A real lab audit, end to end, via SSE (no buffering)
#    mode=lab against one of this deployment's own seeded *.lab fixtures
#    (deploy/seed_lab_domains.py authorizes every ALL_SCENARIOS host —
#    s1_honors_reject.lab is the first of the canonical eight and is
#    always present). This never touches the real internet.
# -----------------------------------------------------------------------
IDEM_KEY="verify-remote-$(date +%s)-$$"
CREATE_BODY=$(cat <<JSON
{"mode":"lab","etld1":"s1_honors_reject.lab","site_url":"http://s1_honors_reject.lab/","authorization":{"ack_version":"verify-remote-1","accepted":true}}
JSON
)
CREATE_RESP_FILE=/tmp/verify-remote-create.$$
CREATE_CODE="$("${CURL[@]}" -o "$CREATE_RESP_FILE" -w '%{http_code}' -X POST "$URL/api/v1/audits" \
  -H "Content-Type: application/json" -H "Idempotency-Key: $IDEM_KEY" -d "$CREATE_BODY" 2>/dev/null)"

AUDIT_ID=""
if [ "$CREATE_CODE" = "202" ]; then
  AUDIT_ID="$(grep -o '"audit_id"[[:space:]]*:[[:space:]]*"[^"]*"' "$CREATE_RESP_FILE" | sed -E 's/.*:"([^"]*)"/\1/')"
fi

if [ -n "$AUDIT_ID" ]; then
  ok "lab_audit_created (audit_id=$AUDIT_ID)"
  # Stream SSE with --no-buffer, wait for a terminal "done" event, 90s cap.
  SSE_FILE=/tmp/verify-remote-sse.$$
  run_with_timeout 90 curl -sS --no-buffer -H "Accept: text/event-stream" \
    "$URL/api/v1/audits/$AUDIT_ID/stream" > "$SSE_FILE" 2>/dev/null
  if grep -q '"event"[[:space:]]*:[[:space:]]*"done"\|event: *done\|"kind"[[:space:]]*:[[:space:]]*"done"' "$SSE_FILE" 2>/dev/null \
     || grep -q 'data:.*"outcome"' "$SSE_FILE" 2>/dev/null; then
    ok "lab_audit_sse_reaches_done"
  else
    bad "lab_audit_sse_reaches_done" "no terminal 'done' event seen within 90s (see $SSE_FILE)"
  fi
  STATUS_CODE="$("${CURL[@]}" -o /tmp/verify-remote-status.$$ -w '%{http_code}' "$URL/api/v1/audits/$AUDIT_ID" 2>/dev/null)"
  if [ "$STATUS_CODE" = "200" ] && grep -qE '"status"[[:space:]]*:[[:space:]]*"(completed|failed|succeeded)"' /tmp/verify-remote-status.$$ 2>/dev/null; then
    ok "lab_audit_terminal_status"
  else
    bad "lab_audit_terminal_status" "HTTP $STATUS_CODE, body: $(cat /tmp/verify-remote-status.$$ 2>/dev/null)"
  fi
  rm -f "$SSE_FILE" /tmp/verify-remote-status.$$
else
  bad "lab_audit_created" "HTTP $CREATE_CODE: $(cat "$CREATE_RESP_FILE" 2>/dev/null)"
  bad "lab_audit_sse_reaches_done" "skipped (no audit_id)"
  bad "lab_audit_terminal_status" "skipped (no audit_id)"
fi
rm -f "$CREATE_RESP_FILE"

# -----------------------------------------------------------------------
# 7) Blocked targets return Arabic rejections (target_blocked, 403)
# -----------------------------------------------------------------------
check_blocked() {
  local label="$1" url_value="$2"
  local body_file="/tmp/verify-remote-blocked-$$.json"
  local code
  code="$("${CURL[@]}" -o "$body_file" -w '%{http_code}' -X POST "$URL/api/v1/audits" \
    -H "Content-Type: application/json" -H "Idempotency-Key: verify-remote-blocked-$$-$RANDOM" \
    -d "{\"mode\":\"live\",\"url\":\"$url_value\",\"authorization\":{\"ack_version\":\"verify-remote-1\",\"accepted\":true}}" 2>/dev/null)"
  if [ "$code" = "403" ] && has_arabic_text "$body_file" \
     && grep -q '"code"[[:space:]]*:[[:space:]]*"target_blocked"' "$body_file" 2>/dev/null; then
    ok "blocked_target($label)"
  else
    bad "blocked_target($label)" "expected 403 target_blocked with Arabic detail, got HTTP $code: $(cat "$body_file" 2>/dev/null)"
  fi
  rm -f "$body_file"
}
check_blocked "loopback_127.0.0.1" "http://127.0.0.1/"
check_blocked "private_ip_10.x" "http://10.0.0.5/"
check_blocked "non_authorized_domain" "https://example-not-authorized-$$.test/"

# -----------------------------------------------------------------------
# 8) Rate limit triggers on repeated POST /audits
#    (Caddyfile's own edge zone: 20 events/min on POST /api/v1/audits,
#    keyed by {remote_host} — defense-in-depth on top of the app's own
#    TIBYAN_RATE_LIMIT_* enforcement; doc/DEPLOY-OCI.md §3.)
# -----------------------------------------------------------------------
SAW_429=0
for i in $(seq 1 30); do
  code="$("${CURL[@]}" -o /dev/null -w '%{http_code}' -X POST "$URL/api/v1/audits" \
    -H "Content-Type: application/json" -H "Idempotency-Key: verify-remote-rl-$$-$i" \
    -d '{"mode":"live","url":"https://rate-limit-probe.test/","authorization":{"ack_version":"verify-remote-1","accepted":true}}' 2>/dev/null)"
  if [ "$code" = "429" ]; then
    SAW_429=1
    break
  fi
done
if [ "$SAW_429" = "1" ]; then
  ok "rate_limit_triggers"
else
  bad "rate_limit_triggers" "no 429 seen after 30 rapid POST /api/v1/audits requests"
fi

# -----------------------------------------------------------------------
# 9) Postgres (5432) and agent_api port closed from the outside
#    (only meaningful once you pass the real VM's public host/IP — on a
#    local test this already demonstrates compose publishes only 80/443;
#    whether the OCI security list ALSO blocks them is a separate,
#    VM-side check this script cannot see from here, see RUNBOOK.md).
# -----------------------------------------------------------------------
check_port_closed() {
  local port="$1" label="$2"
  if run_with_timeout 5 bash -c "echo > /dev/tcp/$HOST/$port" 2>/dev/null; then
    bad "port_closed($label:$port)" "connection SUCCEEDED — should be closed/filtered"
  else
    ok "port_closed($label:$port)"
  fi
}
check_port_closed 5432 postgres
check_port_closed 8100 agent_api

# -----------------------------------------------------------------------
# 10) No secret/key patterns in any response body or header collected above
# -----------------------------------------------------------------------
SECRET_PATTERN='gsk_[A-Za-z0-9]{10,}|xai-[A-Za-z0-9]{10,}|AIza[0-9A-Za-z_-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----'
LEAK_FOUND=0
for f in "$HEADERS" "$HEALTHZ_BODY"; do
  if printf '%s' "$f" | grep -qE "$SECRET_PATTERN"; then LEAK_FOUND=1; fi
done
if [ -f "$META_BODY_FILE" ] && grep -qE "$SECRET_PATTERN" "$META_BODY_FILE" 2>/dev/null; then LEAK_FOUND=1; fi
rm -f "$META_BODY_FILE"
if [ "$LEAK_FOUND" = "0" ]; then
  ok "no_secret_patterns_in_responses"
else
  bad "no_secret_patterns_in_responses" "a gsk_/xai-/AIza/PRIVATE KEY pattern was found in a response body or header"
fi

# -----------------------------------------------------------------------
# Summary
# -----------------------------------------------------------------------
echo
echo "=== verify-remote.sh summary: $PASS passed, $FAIL failed ==="
if [ "$FAIL" -gt 0 ]; then
  printf 'Failed checks: %s\n' "${FAILED_CHECKS[*]}"
  exit 1
fi
exit 0
