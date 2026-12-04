# تشغيل تبيان محلياً (نموذج أولي للهاكاثون — 100% محلي)

هذا الدليل يغطي التشغيل المحلي البحت فقط: Docker لقاعدة البيانات، ووضع
التطوير (dev mode) لـAPI/worker/web. لا نشر، لا CI/CD، لا شهادات، لا Nginx.

## المتطلبات
- **Docker** (Desktop أو المحرك + compose v2) — لقاعدة البيانات فقط.
- **Python 3.12+** (`pyproject.toml`'s `requires-python = ">=3.12"`) مع
  [`uv`](https://docs.astral.sh/uv/) مثبَّتاً. إن لم يكن `uv` على PATH، تعمل
  السكربتات أيضاً عبر `python -m uv` تلقائياً.
- **Node 20+** (لا نسخة مثبَّتة صراحة في `apps/web/package.json`؛ Vite 6
  يحتاج Node 18.18+ / 20+).

## الإعداد
```bash
cp .env.example .env.local
# ثم افتح .env.local وضع GEMINI_API_KEY الحقيقي (إن لم يكن موجوداً مسبقاً)
```

> **ملاحظة واقعية مهمة**: لا توجد اليوم وحدة Pydantic-settings مركزية
> (`tibyan.config` أو شبيه) تقرأ `.env.local` تلقائياً عند إقلاع أي عملية —
> الإعدادات مبعثرة كنداءات `os.environ.get(...)` مباشرة (`public_api/deps.py`،
> `migrations/env.py`، `adapters/llm/config.py`، إلخ). المسار الحقيقي الذي
> يجعل `.env.local` فعّالاً هو أن `scripts/start-local.sh` يُحمِّله
> (`source` + `set -a`) في بيئته الخاصة، فيُورَث تلقائياً لكل عملية فرعية
> (alembic، uvicorn عبر `python -m tibyan`، الـworker، وVite). إن شغّلت أي
> عملية يدوياً خارج السكربت، صدِّر `.env.local` بنفس الطريقة أولاً:
> `set -a; source .env.local; set +a`.

## التشغيل
```bash
./scripts/start-local.sh
```
يشغّل: PostgreSQL (docker compose)، ثم الهجرات الحقيقية (`alembic upgrade
head` — تشمل بذر `ref.entities` عبر الهجرة `0013_seed_entities.py` تلقائياً،
لا نداء `taxonomy_seed` منفصلاً)، ثم بذر ثلاثة نطاقات عرض تجريبية في
`core.authorized_domains`، ثم API وWorker وواجهة الويب كعمليات خلفية، ثم
(B28) `agent_api` الحقيقي، تسجيل عقدة ماسح محلية، وحلقة الماسح الحقيقية —
كعمليات خلفية مستقلة أيضاً. أي خطوة تفشل تطبع خطأ عربياً واضحاً وتتابع
للخطوة التالية (لا تتوقف كامل السكربت).

## مسار الالتقاط الحقيقي (B28)
قبل هذه المرحلة كانت مرحلتا `fetch_policy`/`run_sessions` (queue='capture')
بلا أي مستهلك في التشغيل الفعلي — لا خادم `agent_api` يعمل خارج الاختبارات،
ولا حلقة ماسح. `start-local.sh` يضيف الآن ثلاث خطوات حقيقية بعد API/Worker/web:

1. **`agent_api`** (`python -m tibyan.agent_api`، المنفذ 8100 افتراضياً):
   الخادم الحقيقي لبروتوكول `/agent/v1` (`tibyan.agent_api.server`) —
   كان يعمل داخل عمليات الاختبار فقط حتى الآن.
2. **تسجيل عقدة الماسح** (`tools/register_scan_node.py`، idempotent):
   يولّد مفتاح Ed25519 ويحفظه محلياً في `TIBYAN_NODE_KEY_FILE`
   (افتراضياً `.local-run/scanner-node.key`، ضمن `.gitignore` عبر
   `.local-run/` الموجود أصلاً — **لا يُطبع ولا يُسجَّل أبداً**)، ثم يسجّل
   المفتاح العام في `ops.nodes` بـ`pool='sa'` و
   `capabilities.vantage_verified=false` (تصريح محلي صريح — لا خدمة GeoIP
   حقيقية متاحة لتأكيد الموضع فعلياً، راجع `doc/ASSUMPTIONS.md`).
3. **حلقة الماسح** (`python -m tibyan_scanner`): تتواصل عبر `/agent/v1`
   فقط (بلا اتصال قاعدة بيانات، `.importlinter#scanner-never-imports-api`).
   في كل دورة: `claim` ← تنفيذ حسب المرحلة (`fetch_policy`: `guarded_fetch`
   خام بلا تحويل HTML→نص، مؤجَّل لـP2؛ `run_sessions`: التقاط Chromium
   حقيقي خلف `EgressGuardProxy` ثم رفع حزمة `capture_kind="browser_v1"`)
   ← `complete`/`fail` بكود مغلق، مع نبض قلب أثناء التنفيذ وإيقاف نظيف عند
   SIGINT/SIGTERM.

لا أثر لهذه الخطوات الثلاث على أي فحص خارج `*.lab` — لا فحص لأي موقع خارج
المختبر، ولا مكالمات شبكة خارجية (نفس قيود `TIBYAN_LAB_MODE_ENABLED`
الموجودة من B6/B7).

## نقاط الوصول
- الويب: http://localhost:3000
- API: http://localhost:8000
- توثيق API التفاعلي (Swagger): http://localhost:8000/docs
- `agent_api` (`/agent/v1`، B28): http://localhost:8100 (كل طلب موقَّع
  Ed25519 إلزامياً — زيارته مباشرة بالمتصفح/`curl` بلا توقيع تُرجع 401،
  وهذا هو السلوك الصحيح لا عطلاً)

## الإيقاف
```bash
./scripts/stop-local.sh
```
يوقف عمليات API/worker/web/agent_api/حلقة الماسح (عبر ملفات PID في
`.local-run/`) ثم `docker compose stop postgres` (لا `down -v` — بيانات
القرص تبقى بين التشغيلات).

## التحقق
```bash
./scripts/verify-local.sh
```
ثمانية فحوصات عبر `curl`/`docker exec`/قراءة سجلات (لا pytest، لا npm test،
لا E2E كامل): `GET /healthz`، `GET /` على الويب، `GET /api/v1/meta` عبر
بروكسي Vite، عدد صفوف `ref.entities` > 0، ثم (B28) `agent_api` يرفض طلباً
بلا توقيع بـ401، عقدة ماسح واحدة مسجَّلة على الأقل في `ops.nodes`، حلقة
الماسح بدأت فعلياً (سطرها الأول في `scanner.log`)، ثم رسالة النجاح النهائية.

## السجلات
`.local-run/api.log`، `.local-run/worker.log`، `.local-run/web.log`،
`.local-run/agent_api.log`، `.local-run/register_node.log`،
`.local-run/scanner.log`.
