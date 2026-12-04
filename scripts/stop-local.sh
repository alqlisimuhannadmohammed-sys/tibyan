#!/usr/bin/env bash
# تبيان — إيقاف التشغيل المحلي. يوقف عمليات API/worker/web المسجَّلة بملف
# PID الذي كتبه start-local.sh، ثم يوقف حاوية postgres (stop لا down -v —
# حفاظاً على بيانات القرص بين التشغيلات، لا حذفها).

cd "$(dirname "${BASH_SOURCE[0]}")/.."
RUN_DIR=".local-run"

ok()   { echo "✅ $1"; }
fail() { echo "❌ خطأ: $1" >&2; }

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

stop_pidfile() {
  local name="$1" pidfile="$2"
  if [ -f "$pidfile" ]; then
    local pid winpid
    pid="$(cat "$pidfile")"
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
      # /T يقتل شجرة العمليات كاملة — npm/uv run يُفرّعان عملية ابن فعلية
      # (node/python) قد تنجو من kill العادي على Windows.
      winpid="$(to_winpid "$pid")"
      if command -v taskkill >/dev/null 2>&1 && [ -n "$winpid" ]; then
        taskkill //PID "$winpid" //T //F >/dev/null 2>&1 && ok "تم إيقاف $name (PID $pid)" || fail "تعذّر إيقاف $name (PID $pid)"
      else
        kill "$pid" 2>/dev/null && ok "تم إيقاف $name (PID $pid)" || fail "تعذّر إيقاف $name (PID $pid)"
      fi
    else
      echo "ℹ️  $name غير مُشغَّل (لا PID حي في $pidfile)."
    fi
    rm -f "$pidfile"
  else
    echo "ℹ️  لا ملف PID لـ$name ($pidfile) — ربما لم يُشغَّل بعد."
  fi
}

stop_pidfile "الويب"        "$RUN_DIR/web.pid"
stop_pidfile "حلقة الماسح"  "$RUN_DIR/scanner.pid"
stop_pidfile "agent_api"    "$RUN_DIR/agent_api.pid"
stop_pidfile "Worker"       "$RUN_DIR/worker.pid"
stop_pidfile "API"          "$RUN_DIR/api.pid"

echo "--- إيقاف حاوية postgres (stop، ليس down -v — البيانات تبقى) ---"
if docker compose stop postgres; then
  ok "تم إيقاف postgres (البيانات محفوظة في الحجم tibyan_postgres_data)"
else
  fail "تعذّر إيقاف حاوية postgres."
fi

echo "تم الإيقاف. لإعادة التشغيل: ./scripts/start-local.sh"
