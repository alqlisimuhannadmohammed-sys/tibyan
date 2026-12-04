#!/usr/bin/env bash
# تبيان — تشغيل محلي 100% (هاكاثون). Docker لقاعدة البيانات فقط؛ API/worker/web
# بوضع التطوير كعمليات خلفية حقيقية على هذا الصندوق. انظر LOCAL_RUN.md.
#
# بخلاف سكربتات bash المعتادة، هذا السكربت عمداً لا يستخدم `set -e`: تعليمات
# المالك الصريحة لهذه المهمة تطلب طباعة خطأ عربي واضح عند فشل أي خطوة
# والمتابعة للخطوة التالية بدل إيقاف السكربت كله.

cd "$(dirname "${BASH_SOURCE[0]}")/.."
REPO_ROOT="$(pwd)"
RUN_DIR="$REPO_ROOT/.local-run"
mkdir -p "$RUN_DIR"
PID_FILE="$RUN_DIR/pids.env"
: > "$PID_FILE"

# --- uv: قد لا يكون على PATH مباشرة (لوحظ في هذا الصندوق) — استعمل
# `python -m uv` كبديل حقيقي بدل افتراض وجود الثنائي. ---
if command -v uv >/dev/null 2>&1; then
  UV=(uv)
elif command -v python >/dev/null 2>&1 && python -m uv --version >/dev/null 2>&1; then
  UV=(python -m uv)
else
  UV=(uv) # سيفشل أدناه بخطأ واضح إن لم يتوفر أصلاً
fi

ok()   { echo "✅ $1"; }
fail() { echo "❌ خطأ: $1 — المتابعة للخطوة التالية." >&2; }

# Windows: بدون هذا، أي `print()` عربي (مثل "Worker يعمل" أدناه) يفشل فعلياً
# بـUnicodeEncodeError على ترميز الطرفية الافتراضي (cp1252) — تم رصد هذا
# حرفياً عند التشغيل الفعلي لهذا السكربت، وCLAUDE.md ينص على هذا صراحة.
export PYTHONUTF8=1
# ملفات السجل عبارة عن ملفات عادية لا طرفية — بايثون يخزّن stdout مؤقتاً
# افتراضياً في هذه الحالة؛ بدون هذا، طبعات مثل "Worker يعمل" قد لا تظهر في
# السجل إلا بعد مدة طويلة (رُصد فعلياً).
export PYTHONUNBUFFERED=1

# يوقف أي عملية سابقة متتبَّعة بملف PID من تشغيل سابق لهذا السكربت — إعادة
# تشغيل بلا هذا تُكدّس عمليات مكرّرة (ولوحظ فعلياً أن Vite عندها ينتقل
# صامتاً لمنفذ آخر غير 3000 بدل الفشل بوضوح).
# `$!`/PID الملفوظ من bash هو رقم داخلي بمساحة PID خاصة بـGit Bash/MSYS، لا
# يفهمه `taskkill` الحقيقي لويندوز مباشرة (رُصد فعلياً: "process not found")
# — `/proc/<pid>/winpid` هو ما يُترجمه لرقم عملية Windows الحقيقي.
to_winpid() {
  local pid="$1"
  if [ -r "/proc/$pid/winpid" ]; then
    cat "/proc/$pid/winpid" 2>/dev/null
  else
    echo "$pid"
  fi
}

stop_stale() {
  local pidfile="$1"
  if [ -f "$pidfile" ]; then
    local pid winpid
    pid="$(cat "$pidfile" 2>/dev/null)"
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
      # /T يقتل شجرة العمليات كاملة — `npm run dev`/`uv run` يُفرّعان عملية
      # ابن (node/alembic الفعلية) قد تنجو من `kill` العادي على Windows.
      winpid="$(to_winpid "$pid")"
      if command -v taskkill >/dev/null 2>&1 && [ -n "$winpid" ]; then
        taskkill //PID "$winpid" //T //F >/dev/null 2>&1
      else
        kill "$pid" 2>/dev/null
      fi
      sleep 1
    fi
    rm -f "$pidfile"
  fi
}
stop_stale "$RUN_DIR/api.pid"
stop_stale "$RUN_DIR/worker.pid"
stop_stale "$RUN_DIR/web.pid"
stop_stale "$RUN_DIR/agent_api.pid"
stop_stale "$RUN_DIR/scanner.pid"

# --- تحميل .env.local في بيئة هذا السكربت (ثم تُورَث لكل عملية فرعية) ---
# لا توجد وحدة Pydantic-settings مركزية تقرأ .env.local تلقائياً اليوم
# (راجع LOCAL_RUN.md) — هذا الاستيراد اليدوي هو المسار الحقيقي الوحيد.
if [ -f "$REPO_ROOT/.env.local" ]; then
  set -a
  # shellcheck disable=SC1091
  source "$REPO_ROOT/.env.local"
  set +a
  ok "تم تحميل .env.local"
else
  fail ".env.local غير موجود — انسخ .env.example إليه وضع مفتاح Gemini أولاً."
fi

# ---------------------------------------------------------------------------
# 1) PostgreSQL عبر docker compose
# ---------------------------------------------------------------------------
# STABILIZE item 3(c): a real, previously-missing bounded wait for the
# Docker DAEMON itself (not just the postgres container) -- the real
# incident this fix responds to was Docker Desktop itself having
# crashed; without this, `docker compose up -d postgres` right below
# would fail immediately ("cannot connect to the Docker daemon") the
# moment this script ran before Docker Desktop had finished starting
# back up (e.g. right after its own autostart-at-login, or right after
# the user manually relaunched it), and this script would then limp
# forward with no real database at all rather than simply waiting a
# bounded amount of time for the daemon to become reachable.
echo "--- انتظار جاهزية خدمة Docker نفسها (مهلة محدودة) ---"
DOCKER_READY=0
for _ in $(seq 1 90); do
  if docker info >/dev/null 2>&1; then
    DOCKER_READY=1
    break
  fi
  sleep 2
done
if [ "$DOCKER_READY" = "1" ]; then
  ok "خدمة Docker جاهزة"
else
  fail "خدمة Docker لم تستجب خلال 3 دقائق — تأكد أن Docker Desktop يعمل فعلياً. المتابعة رغم ذلك (ستفشل خطوة postgres التالية بوضوح)."
fi

echo "--- 1) تشغيل PostgreSQL (docker compose) ---"
if docker compose up -d postgres; then
  ok "تم تشغيل حاوية postgres"
else
  fail "تعذّر تشغيل docker compose — تحقق من تشغيل Docker Desktop."
fi

echo "--- انتظار جاهزية PostgreSQL (healthcheck، حتى 3 دقائق) ---"
PG_READY=0
for _ in $(seq 1 90); do
  STATUS="$(docker inspect --format='{{.State.Health.Status}}' "$(docker compose ps -q postgres 2>/dev/null)" 2>/dev/null || echo "")"
  if [ "$STATUS" = "healthy" ]; then
    PG_READY=1
    break
  fi
  sleep 2
done
if [ "$PG_READY" = "1" ]; then
  ok "PostgreSQL جاهز (healthy)"
else
  fail "PostgreSQL لم يصبح healthy خلال المهلة — تابع رغم ذلك."
fi

# ---------------------------------------------------------------------------
# 2) الهجرات الحقيقية (SQL يدوي عبر alembic، لا autogenerate — CLAUDE.md)
# ---------------------------------------------------------------------------
echo "--- 2) تطبيق الهجرات (alembic upgrade head) ---"
MIGRATE_URL="${TIBYAN_MIGRATE_DATABASE_URL:-$DATABASE_SYNC_URL}"
if [ -n "$MIGRATE_URL" ] && (cd apps/api && TIBYAN_MIGRATE_DATABASE_URL="$MIGRATE_URL" "${UV[@]}" run alembic -c alembic.ini upgrade head); then
  ok "تم تطبيق الهجرات (يشمل بذر ref.entities عبر 0013_seed_entities — لا حاجة لنداء taxonomy_seed منفصل هنا)"
else
  fail "فشل تطبيق الهجرات — تحقق من PostgreSQL ومن TIBYAN_MIGRATE_DATABASE_URL."
fi

# ---------------------------------------------------------------------------
# 3) بذر نطاقات العرض التجريبية (core.authorized_domains) — ليست جزءاً من
#    الهجرات الرسمية، بل بيانات عرض توضيحي محلي فقط (SEC-06).
# ---------------------------------------------------------------------------
echo "--- 3) بذر core.authorized_domains التجريبية ---"
PG_CONTAINER="$(docker compose ps -q postgres 2>/dev/null)"
if [ -n "$PG_CONTAINER" ]; then
  if docker exec "$PG_CONTAINER" psql -U tibyan -d tibyan -v ON_ERROR_STOP=1 -c "
    INSERT INTO core.authorized_domains (etld1, basis, authorized_by, expires_at) VALUES
      ('example.com', 'demo', 'owner', now() + interval '30 days'),
      ('wikipedia.org', 'demo', 'owner', now() + interval '30 days'),
      ('gov.sa', 'demo', 'owner', now() + interval '30 days')
    ON CONFLICT (etld1) DO NOTHING;
  "; then
    ok "تم بذر النطاقات التجريبية الثلاثة (أو كانت موجودة مسبقاً)"
  else
    fail "فشل بذر core.authorized_domains."
  fi
else
  fail "تعذّر العثور على حاوية postgres لبذر النطاقات."
fi

# ---------------------------------------------------------------------------
# 4) API (uvicorn --reload، خلفية)
# ---------------------------------------------------------------------------
echo "--- 4) تشغيل API على المنفذ 8000 ---"
(cd apps/api && nohup "${UV[@]}" run python -m tibyan >"$RUN_DIR/api.log" 2>&1 & echo $! > "$RUN_DIR/api.pid") 2>/dev/null
if [ -s "$RUN_DIR/api.pid" ]; then
  echo "API_PID=$(cat "$RUN_DIR/api.pid")" >> "$PID_FILE"
  ok "API يعمل في الخلفية (PID $(cat "$RUN_DIR/api.pid")، السجل: $RUN_DIR/api.log)"
else
  fail "تعذّر تشغيل API في الخلفية."
fi

# ---------------------------------------------------------------------------
# 5) Worker (حلقة سحب، خلفية)
# ---------------------------------------------------------------------------
echo "--- 5) تشغيل Worker ---"
(cd apps/api && nohup "${UV[@]}" run python -m tibyan.worker >"$RUN_DIR/worker.log" 2>&1 & echo $! > "$RUN_DIR/worker.pid") 2>/dev/null
if [ -s "$RUN_DIR/worker.pid" ]; then
  echo "WORKER_PID=$(cat "$RUN_DIR/worker.pid")" >> "$PID_FILE"
  ok "Worker يعمل في الخلفية (PID $(cat "$RUN_DIR/worker.pid")، السجل: $RUN_DIR/worker.log)"
else
  fail "تعذّر تشغيل Worker في الخلفية."
fi

# ---------------------------------------------------------------------------
# 6) Web (Vite dev server، خلفية) -- STABILIZE: الآن اختياري فقط
# ---------------------------------------------------------------------------
# STABILIZE (root-caused live): النشر الحقيقي (deploy/stable/start.ps1،
# المهمة المجدولة) لا يحتاج هذا الخادم إطلاقاً -- الرابط العام يُخدَّم
# بالكامل عبر scripts/tunnel-proxy.mjs الذي يقرأ apps/web/dist الثابتة
# مباشرة من القرص (SSR fetch/proxy إلى :8000 فقط لـ/api، لا علاقة له
# بالمنفذ 3000 على الإطلاق -- تحقَّق من هذا مباشرة بقراءة الكود). الضرر
# الحقيقي الذي سبّبه هذا الخادم: مراقب الملفات الخاص به (chokidar) يفتح
# مقابض حقيقية على كل ملف ضمن apps/web أثناء مراقبته لإعادة التحميل
# الحي -- بما فيها dist-build-tmp/dist-old-build فور إنشائهما أثناء بناء
# الإنتاج -- وهذا بالضبط ما كان يمنع Rename-Item من نقل البناء الجديد
# إلى dist (Access denied حرفياً)، فتختفي dist كلياً. مُعطَّل افتراضياً
# الآن؛ يُفعَّل صراحة فقط عند تعيين TIBYAN_START_WEB_DEV_SERVER=1 (لتطوير
# محلي تفاعلي يحتاج فعلاً خادم Vite الحي على المنفذ 3000) -- deploy/
# stable/start.ps1 لا يعيّن هذا المتغيّر إطلاقاً، فلا يبدأ هذا الخادم في
# مسار النشر المستقر أبداً.
echo "--- 6) واجهة الويب الحية (Vite dev server) ---"
if [ "${TIBYAN_START_WEB_DEV_SERVER:-}" = "1" ]; then
  (cd apps/web && nohup npm run dev >"$RUN_DIR/web.log" 2>&1 & echo $! > "$RUN_DIR/web.pid") 2>/dev/null
  if [ -s "$RUN_DIR/web.pid" ]; then
    echo "WEB_PID=$(cat "$RUN_DIR/web.pid")" >> "$PID_FILE"
    ok "الويب (Vite dev) يعمل في الخلفية (PID $(cat "$RUN_DIR/web.pid")، السجل: $RUN_DIR/web.log) -- طُلب صراحة عبر TIBYAN_START_WEB_DEV_SERVER=1."
  else
    fail "تعذّر تشغيل خادم الويب في الخلفية."
  fi
else
  ok "تخطّي خادم Vite الحي (غير مطلوب للنشر المستقر -- الرابط العام يُخدَّم عبر apps/web/dist الثابتة + scripts/tunnel-proxy.mjs). فعِّله بـ TIBYAN_START_WEB_DEV_SERVER=1 إن احتجت تطويراً تفاعلياً محلياً."
fi

# ---------------------------------------------------------------------------
# 7) agent_api الحقيقي (B28) — مسار /agent/v1 الذي يستهلكه الماسح،
#    منفذ 8100 افتراضياً، خلفية.
# ---------------------------------------------------------------------------
echo "--- 7) تشغيل agent_api على المنفذ ${TIBYAN_AGENT_API_PORT:-8100} ---"
AGENT_API_DATABASE_URL="${DATABASE_URL:-$DATABASE_SYNC_URL}"
if [ -n "$AGENT_API_DATABASE_URL" ]; then
  (cd apps/api && DATABASE_URL="$AGENT_API_DATABASE_URL" nohup "${UV[@]}" run python -m tibyan.agent_api \
    >"$RUN_DIR/agent_api.log" 2>&1 & echo $! > "$RUN_DIR/agent_api.pid") 2>/dev/null
  if [ -s "$RUN_DIR/agent_api.pid" ]; then
    echo "AGENT_API_PID=$(cat "$RUN_DIR/agent_api.pid")" >> "$PID_FILE"
    ok "agent_api يعمل في الخلفية (PID $(cat "$RUN_DIR/agent_api.pid")، السجل: $RUN_DIR/agent_api.log)"
  else
    fail "تعذّر تشغيل agent_api في الخلفية."
  fi
else
  fail "لا DATABASE_URL — تعذّر تشغيل agent_api."
fi

# ---------------------------------------------------------------------------
# 8) تسجيل عقدة الماسح (idempotent) — Ed25519، مفتاح خاص محفوظ محلياً فقط
#    (TIBYAN_NODE_KEY_FILE، ضمن .gitignore via .local-run/، لا يُطبع أبداً).
#    pool='sa' تصريحاً محلياً للتطوير فقط (capabilities.vantage_verified=
#    false — لا GeoIP حقيقي متاح، راجع doc/ASSUMPTIONS.md).
# ---------------------------------------------------------------------------
echo "--- 8) تسجيل عقدة الماسح المحلية ---"
export TIBYAN_NODE_KEY_FILE="${TIBYAN_NODE_KEY_FILE:-$RUN_DIR/scanner-node.key}"
if [ -n "$AGENT_API_DATABASE_URL" ]; then
  if DATABASE_URL="$AGENT_API_DATABASE_URL" "${UV[@]}" run python tools/register_scan_node.py \
    >"$RUN_DIR/register_node.log" 2>&1; then
    ok "تم تسجيل/تحديث عقدة الماسح (راجع $RUN_DIR/register_node.log)"
  else
    fail "فشل تسجيل عقدة الماسح — راجع $RUN_DIR/register_node.log."
  fi
else
  fail "لا DATABASE_URL — تعذّر تسجيل عقدة الماسح."
fi

# ---------------------------------------------------------------------------
# 9) حلقة الماسح الحقيقية (B28) — تتواصل عبر /agent/v1 فقط، بلا اتصال
#    بقاعدة البيانات، خلفية. تحتاج TIBYAN_LAB_MODE_ENABLED=1 فقط لتشغيل
#    سيناريوهات المختبر (لا أثر لها على فحص حي).
# ---------------------------------------------------------------------------
echo "--- 9) تشغيل حلقة الماسح ---"
(cd apps/scanner && nohup "${UV[@]}" run python -m tibyan_scanner \
  >"$RUN_DIR/scanner.log" 2>&1 & echo $! > "$RUN_DIR/scanner.pid") 2>/dev/null
if [ -s "$RUN_DIR/scanner.pid" ]; then
  echo "SCANNER_PID=$(cat "$RUN_DIR/scanner.pid")" >> "$PID_FILE"
  ok "حلقة الماسح تعمل في الخلفية (PID $(cat "$RUN_DIR/scanner.pid")، السجل: $RUN_DIR/scanner.log)"
else
  fail "تعذّر تشغيل حلقة الماسح في الخلفية."
fi

echo ""
echo "🎉 تبيان يعمل على http://localhost:3000"
echo "   (تحقق فعلي: ./scripts/verify-local.sh — السجلات في $RUN_DIR/*.log)"
