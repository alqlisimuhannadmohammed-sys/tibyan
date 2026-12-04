#!/usr/bin/env bash
# تبيان — التحقق الفعلي الوحيد المطلوب لهذه المهمة: فحوصات عبر curl/docker
# exec/قراءة سجلات فقط. لا pytest، لا npm test، لا E2E الكامل، لا axe-core
# (تعليمات المالك الصريحة لهذه المهمة). امتدت B28 الفحوصات الخمسة الأصلية
# بثلاثة فحوص إضافية لـagent_api/عقدة الماسح/حلقة الماسح.

cd "$(dirname "${BASH_SOURCE[0]}")/.."
RUN_DIR=".local-run"

PASS=1

check() {
  local desc="$1" result="$2"
  if [ "$result" = "1" ]; then
    echo "✅ $desc"
  else
    echo "❌ $desc"
    PASS=0
  fi
}

# (a) GET /healthz == {"status": "ok"} شكلاً حقيقياً (routes_health.py)
HEALTHZ="$(curl -s --max-time 5 http://localhost:8000/healthz)"
if echo "$HEALTHZ" | grep -q '"status"[[:space:]]*:[[:space:]]*"ok"'; then
  check "GET /healthz يرجع status=ok" 1
else
  check "GET /healthz يرجع status=ok (حصل عليه: ${HEALTHZ:-<لا رد>})" 0
fi

# (b) GET / على الويب يرجع HTML
WEB_ROOT="$(curl -s --max-time 5 http://localhost:3000)"
if echo "$WEB_ROOT" | grep -qi "<html"; then
  check "GET http://localhost:3000 يرجع HTML" 1
else
  check "GET http://localhost:3000 يرجع HTML" 0
fi

# (c) GET /api/v1/meta عبر بروكسي Vite يرجع JSON حقيقي من الخادم
META="$(curl -s --max-time 5 http://localhost:3000/api/v1/meta)"
if echo "$META" | grep -q '"taxonomy_version"'; then
  check "GET /api/v1/meta عبر بروكسي Vite يرجع JSON (taxonomy_version)" 1
else
  check "GET /api/v1/meta عبر بروكسي Vite يرجع JSON (حصل عليه: ${META:-<لا رد>})" 0
fi

# (d) عدد صفوف ref.entities > 0 (بذرها 0013_seed_entities عبر alembic)
PG_CONTAINER="$(docker compose ps -q postgres 2>/dev/null)"
if [ -n "$PG_CONTAINER" ]; then
  COUNT="$(docker exec "$PG_CONTAINER" psql -U tibyan -d tibyan -t -A -c "SELECT count(*) FROM ref.entities;" 2>/dev/null | tr -d '[:space:]')"
  if [ -n "$COUNT" ] && [ "$COUNT" -gt 0 ] 2>/dev/null; then
    check "ref.entities يحتوي $COUNT صف (> 0)" 1
  else
    check "ref.entities يحتوي صفوفاً (> 0) — العدد الفعلي: ${COUNT:-<تعذّر القراءة>}" 0
  fi
else
  check "عدد صفوف ref.entities > 0 (تعذّر العثور على حاوية postgres)" 0
fi

# (e) agent_api (B28): بلا توقيع Ed25519 صحيح يجب أن يرفض بـ401 — هذا يثبت
#     أن الخادم يعمل فعلاً *و* يفرض التحقق (لا 404/لا اتصال مرفوض).
AGENT_API_PORT="${TIBYAN_AGENT_API_PORT:-8100}"
AGENT_API_CODE="$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "http://localhost:$AGENT_API_PORT/egress-echo")"
if [ "$AGENT_API_CODE" = "401" ]; then
  check "agent_api يعمل على المنفذ $AGENT_API_PORT ويرفض طلباً بلا توقيع (401)" 1
else
  check "agent_api يعمل على المنفذ $AGENT_API_PORT ويرفض طلباً بلا توقيع (401) — حصل عليه: ${AGENT_API_CODE:-<لا رد>}" 0
fi

# (f) عقدة الماسح مسجَّلة فعلاً في ops.nodes (B28: tools/register_scan_node.py)
if [ -n "$PG_CONTAINER" ]; then
  NODE_COUNT="$(docker exec "$PG_CONTAINER" psql -U tibyan -d tibyan -t -A -c \
    "SELECT count(*) FROM ops.nodes WHERE role = 'scanner' AND status = 'active';" 2>/dev/null | tr -d '[:space:]')"
  if [ -n "$NODE_COUNT" ] && [ "$NODE_COUNT" -gt 0 ] 2>/dev/null; then
    check "عقدة ماسح واحدة مسجَّلة على الأقل في ops.nodes ($NODE_COUNT)" 1
  else
    check "عقدة ماسح مسجَّلة في ops.nodes — العدد الفعلي: ${NODE_COUNT:-<تعذّر القراءة>}" 0
  fi
else
  check "عقدة ماسح مسجَّلة في ops.nodes (تعذّر العثور على حاوية postgres)" 0
fi

# (g) حلقة الماسح الحقيقية تعمل — لا خادم HTTP خاصاً بها لفحصه، فالفحص هنا
#     هو سطر بدء التشغيل الحقيقي في سجلها الخاص (لا PID وحده، الذي قد يكون
#     حياً بعد عطل مبكر في `main()`).
if [ -f "$RUN_DIR/scanner.log" ] && grep -q "tibyan_scanner: key_id=" "$RUN_DIR/scanner.log" 2>/dev/null; then
  check "حلقة الماسح بدأت فعلياً (راجع $RUN_DIR/scanner.log)" 1
else
  check "حلقة الماسح بدأت فعلياً (راجع $RUN_DIR/scanner.log)" 0
fi

echo ""
if [ "$PASS" = "1" ]; then
  echo "🎉 تبيان يعمل على http://localhost:3000"
  exit 0
else
  echo "⚠️  فحص واحد أو أكثر فشل أعلاه — تبيان لا يعمل بالكامل بعد."
  exit 1
fi
