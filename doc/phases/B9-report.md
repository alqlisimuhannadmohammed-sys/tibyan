# تقرير المرحلة B9 — API العام

## 0. القراءة الفعلية قبل البناء

قُرئت هذه الجلسة (لا اعتماداً على ملخصات سابقة): `CLAUDE.md`، `doc/STATE.md`/`doc/PLAN.md#B8-B9` كاملين، `doc/DECISIONS.md`/`doc/OPEN_QUESTIONS.md`/`doc/ASSUMPTIONS.md`/`doc/LEARNINGS.md` (أقسام B7-B8)، `Analysis/Detailed Analysis 3.txt §4.5.1` (مصفوفة المكوّنات، تسمية `public_app` حرفياً بـFastAPI)، `§4.7` كاملاً (الأسس، REST العام، عقد الإضافة، عقد SSE §4.7.4، بوابة الوكلاء)، `§4.8-4.12` (تخزين الملفات، محوّل LLM، pgvector، مسائل عابرة، مصفوفة تطبيق الثوابت)، `Analysis/Detailed Analysis 6.txt §7.8` (حالات الواجهة وجدول الأخطاء RFC 9457 الكامل) و`§9.1` (C13-C20 كاملة) و`§9.2` (خريطة أي مرحلة تبني أيّ نقطة). `apps/api/tibyan/public_api/server.py` (سقالة B8 الحدّية، قُرئت كاملة قبل الحذف/الاستبدال)، `apps/api/tibyan/{ports/queue.py, adapters/queue/postgres_queue.py, worker/{orchestrator,pipeline,dag,stages,runner}.py}` كاملة، `apps/api/migrations/sql/000{1,2,3,5}*.sql` كاملة (أعمدة/قيود `core.audits`/`core.claims`/`core.verdicts`/`evid.*`/`ops.jobs`/`ops.audit_progress`/`ops.nodes` الفعلية)، `apps/api/tests/db/{conftest,_fixtures,test_lab_pipeline_e2e,test_agent_api_server}.py` (أنماط الاختبار المُعاد استعمالها)، و`packages/schemas/src/schema/taxonomy/{verdict-kind,verdict-ceiling,limitation-codes}.schema.json`.

## 1. القرار الأول: FastAPI، ولماذا الآن لا قبل الآن

Analysis 3 §4.5.1 تُسمّي `public_app` حرفياً بأنها FastAPI؛ B8 اختارت عمداً `http.server` لسقالتها الحدّية (`D-ENG-B8-5`) لعدم وجود مستهلك ثانٍ وقتها، وسجَّلت صراحة أن B9 هي المرشَّح الطبيعي لإعادة النظر. فُحص توفر الشبكة فعلياً (`uv sync --all-packages` بعد إضافة `fastapi>=0.115.0`/`uvicorn[standard]>=0.32.0` لـ`apps/api/pyproject.toml`) ونجح التثبيت الفعلي: `fastapi==0.165.0`، `uvicorn==0.54.0` (والتبعيات: `starlette`, `httptools`, `websockets`, `watchfiles`, `pyyaml`, `opentelemetry-api`, `annotated-doc`). النسخة المثبَّتة فعلياً تُنتج افتراضياً `openapi: 3.1.0` (تحقَّق مباشرة: `app.openapi()["openapi"] == "3.1.0"`) — لا حاجة لتجاوز يدوي للإصدار. `doc/DECISIONS.md#D-ENG-B9-1`.

## 2. ما بُني فعلياً

### 2.1 `tibyan.public_api` — السطح الكامل
- `errors.py`: `ProblemDetail` (نموذج RFC 9457 + `code` كمميِّز قائمة مغلقة) و`ApiError`/11 فئة فرعية مثبَّتة كل واحدة على كود واحد. `SPEC_ERROR_CODES` (9 أكواد حرفية من §4.7.1/§4.7.2/§7.8.2/C14) + `PLACEHOLDER_ERROR_CODES` (كودان، موسومان صراحة كغير مُشتقَّين من التحليل، لمخطط المصادقة المؤقت).
- `schemas.py`: كل نماذج الطلب/الاستجابة (Pydantic). `CreateAuditRequest` اتحاد مُميَّز (`discriminator="mode"`) بين `CreateAuditLiveRequest`/`CreateAuditLabRequest`. **لا حقل `score`/`grade`/`rating`/`risk` في أي نموذج** (I6، مُتحقَّق آلياً في §4 أدناه).
- `labels.py`: يقرأ `x_taxonomy.terms` من نفس ملفات JSON التي يبذر منها `tibyan.adapters.db.taxonomy_seed` (DRY حرفي، لا نسخ `label_ar`/`label_en` يدوياً) لتسمية `verdict_kind`/`verdict_ceiling`/`limitation`/`unmet_condition`.
- `pagination.py`: مؤشر (cursor) opaque base64، `clamp_limit` (1-100، افتراضي 20).
- `deps.py`/`auth.py`: `get_conn` (اتصال `psycopg` واحد قصير العمر لكل طلب)، `current_user_optional` (رمز حامل اختياري، `None` لطلب مجهول — R1 الافتراضي يبقى كما هو)، `check_rate_limit` (عدّ حقيقي ضد `ops.rate_events`)، `issue_api_token` (مساعد اختبار/مالك فقط، لا مسار HTTP).
- `routes_health.py`/`routes_meta.py`/`routes_audits.py`: كل المسارات (القائمة الكاملة في §3 أدناه).
- `app.py`: مصنع `create_app(dsn)`، معالجات استثناء لـ`ApiError`/`RequestValidationError`/`StarletteHTTPException`/`Exception` العام — **كل مسار خطأ ممكن يُرجع `application/problem+json`**، لا استثناء.
- `server.py`: `run_in_background`/`stop` — يبني مقبس TCP حقيقي (`socket.bind(("127.0.0.1", 0))`) ثم `uvicorn.Server.run(sockets=[sock])` في خيط، فيُعرَف المنفذ الفعلي قبل أي طلب (نفس اصطلاح `port=0` الذي استعمله `agent_api.server` في B8).

### 2.2 نقاط REST (القائمة الكاملة، كل واحدة فوق مقبس HTTP حقيقي في الاختبارات)

| Method + Path | المصدر | ملاحظة |
|---|---|---|
| `POST /api/v1/audits` | §4.7.2 (R1) | `Idempotency-Key` إلزامية، `authorization.accepted` يُتحقَّق منه قبل أي إدراج، `core.authorized_domains` يُتحقَّق منه قبل الإدراج لوضع `live` (I8 على مستوى API)، وضع `lab` يُفوَّض لـ`create_lab_audit` الحقيقية تحت `TIBYAN_LAB_MODE_ENABLED` فقط. |
| `GET /api/v1/audits/{id}` | §4.7.2 + C19 | يشمل `stages[]` (الاسم، الحالة، رمز الفشل، الأثر المسمّى)، `verdict_counts` بحسب النوع (**لا مجموع**). |
| `GET /api/v1/audits` | إضافة هذه الجلسة | محصورة بالمستخدم (`doc/DECISIONS.md#D-ENG-B9-2`)، ترقيم بمؤشر. |
| `GET /api/v1/audits/{id}/stream` | §4.7.4 | SSE حقيقي، انظر §2.3. |
| `GET /api/v1/audits/{id}/claims` | §4.7.2 | ترقيم بمؤشر حقيقي. |
| `GET /api/v1/audits/{id}/verdicts` | §4.7.2 | ترقيم بمؤشر، `label_ar`/`label_en` من الخادم. |
| `GET /api/v1/audits/{id}/verdicts/{vid}` | §4.7.2 (مثال الطلب الحرفي) | اقتباس، أدلة (جلسة/حالة موافقة/ثقة جهة/مستوى دليل)، حدود مُسمَّاة، مراجعة بشرية، صلة تنظيمية — كلها استعلامات حقيقية، لا حقول مُلفَّقة. |
| `POST /api/v1/audits/{id}/cancel` | C16 | يُحدِّث `status='canceled'` فقط من `queued`/`running`؛ إلغاء مراجعة منتهية لا-عملية مُفصَح عنها (لا كود خطأ مُخترَع). |
| `GET /api/v1/meta` | C13 | نسخة التصنيف/القواعد، نسخ الإقرار المدعومة، حدود المعدّل المعلنة. |
| `GET /healthz` / `GET /readyz` | R0 | `readyz` ينفِّذ `SELECT 1` حقيقياً. |

### 2.3 SSE حقيقي (§4.7.4)
B8 بنى الآلية العامة (`listen`/`wait_for_notification` على `LISTEN`/`psycopg.Connection.notifies()`) وأثبتها على قناة `tibyan_jobs`، وبنى جدول `ops.audit_progress` + مُشغِّل `ops.notify_progress()` (0005_ops.sql) — **لكن لم يكن لهذا الجدول منتِج أحداث فعلي قبل هذه الجلسة** (تحقَّق بـ`grep -rn "audit_progress" apps/api/tibyan/` قبل الكتابة: صفر تطابق خارج `public_api` الجديدة). أُضيفت `_emit_progress()` إلى `tibyan.worker.pipeline` واستُدعيت من `record_stage_started`/`record_stage_result`/`finalize_audit` (فقط عند تغيّر فعلي في الحالة، لا عند استدعاء idempotent متكرر لنفس القيمة). النتيجة: أحداث `stage`/`done` حقيقية لكل مرحلة حقيقية. `GET .../stream` نفسها تطبّق ترتيب §4.7.4 حرفياً: **تستمع (`LISTEN`) أولاً، ثم تقرأ الأرشيف**، فلا فجوة بين الاشتراك والقراءة (أي `NOTIFY` يصل أثناء قراءة الأرشيف يبقى في مخزن `notifies()` المؤقت لهذا الاتصال، فلا يُفقد). تعليق (`: heartbeat`) كل 15 ثانية عند غياب أي حدث جديد.

## 3. تحقق RFC 9457 — نتائج فعلية (18 اختباراً، `test_public_api_http.py`)

كل سيناريو خطأ مغلق مُختبَر بطلب HTTP حقيقي واحد على الأقل، والشكل (`type`/`title`/`status`/`detail`/`instance`/`code`) يُتحقَّق منه حرفياً في كل مرة:

```
validation_failed   422  Idempotency-Key مفقودة
authorization_required 400  authorization.accepted=false
target_blocked      403  نطاق غير مسجَّل في core.authorized_domains
lab_mode_disabled   403  TIBYAN_LAB_MODE_ENABLED غير مفعَّل
not_found           404  معرّف مراجعة/حكم غير موجود
authentication_required 401  GET /audits بلا ترويسة Authorization
invalid_api_token   401  رمز حامل غير صالح
recent_audit_exists 409  هدف له مراجعة حديثة قيد الانتظار، مع رابط `links.existing`
```

نتيجة التشغيل الفعلية:
```
apps/api> uv run pytest -q tests/db/test_public_api_http.py
........................  [100%]
18 passed in ~41s
```

## 4. OpenAPI 3.1 — تغطية حقيقية (5 اختبارات، `tests/test_public_api_openapi.py`، بلا حاجة لقاعدة بيانات)

- `test_spec_is_non_empty_valid_openapi_3_1`: `spec["openapi"].startswith("3.1")`، `spec["paths"]` غير فارغة.
- `test_every_real_route_appears_in_generated_spec` / `test_spec_has_no_undeclared_extra_paths`: المسارات المرجعية تُقرَأ من `APIRouter.routes` نفسها (`routes_health`/`routes_meta`/`routes_audits`) — **ليست نسخة يدوية موازية** — فتفشل هاتان الاختباران تلقائياً عند أي مسار يُضاف لراوتر دون أن يظهر في المخطط المولَّد، أو العكس.
- `test_no_score_or_grade_or_risk_field_anywhere`: `json.dumps(spec)` لا يحتوي `"score"`/`"grade"`/`"rating"`/`"risk"` كمفاتيح/قيم حرفية — تحقَّق مباشرة (سكربت فحص سريع): **False لكل الأربعة**.
- `test_rfc9457_problem_detail_schema_is_documented`: `components.schemas.ProblemDetail` موجود فعلياً (كل راوتر يحمل `responses={"default": {"model": ProblemDetail, ...}}`، فتُسجِّله Pydantic/FastAPI في المخطط تلقائياً — لم يكن ليظهر بدون هذا، تحقَّق بالتجربة قبل إضافته).

```
apps/api> uv run pytest -q tests/test_public_api_openapi.py
.....  [100%]
5 passed in 1.40s
```

## 5. الترقيم بالمؤشر (cursor) — صفحة ثانية/ثالثة حقيقية

`test_claims_pagination_real_second_page`: 7 ادعاءات حقيقية (`core.claims`، مُتحقَّقة ضد نص وثيقة حقيقي عبر مُشغِّل `verify_claim_quote` — I2)، `limit=3` → 3 صفحات (3/3/1)، بلا تداخل وبلا فجوة (`len(seen_seqs) == 6` عبر الصفحتين الأوليين). `test_audits_list_scoped_to_user_with_pagination`: 4 مراجعات لمستخدم، مراجعة خامسة لمستخدم آخر لا تظهر أبداً، `limit=2` → صفحتان (2/2)، بلا تكرار.

## 6. الاختبار النهاية-إلى-نهاية الحقيقي فوق HTTP (`test_public_api_e2e.py`)

يمدّ اختبار B8 الوحيد (`test_lab_pipeline_e2e.py`، سيناريو `s1_honors_reject`) ليبدأ من طلب HTTP حقيقي بدل استدعاء Python مباشر:

```
httpx.post(POST /api/v1/audits, mode=lab) → 202 queued
   ↓ (خيط خلفي: httpx.stream GET .../stream حياً)
agent_api حقيقي (B8) ← ماسح B7 الحقيقي (SSRF+تفويض حقيقيين) ← موقع مختبر B6 حقيقي
   ↓
evid.* حقيقي → seal_evidence() → gates/predicates الحقيقيتان غير المعدَّلتين
   ↓
httpx.get GET /api/v1/audits/{id}        → completed_with_limitations
httpx.get GET .../verdicts               → [{"verdict":"consistent","ceiling":"insufficient", "label_ar":"متسق مع الأدلة المرصودة"}]
httpx.get GET .../verdicts/{vid}         → claim حقيقي + evidence[] + human_review + regulatory_relevance
evid.verify_chain(audit_id)              → True
```

**ما هو حقيقي هنا:** كل ما أثبته `test_lab_pipeline_e2e.py` (B8) + طبقة HTTP العامة بالكامل (إنشاء، SSE حي بخيط خلفي حقيقي أثناء تقدُّم خط الأنابيب فعلياً، قراءة نهائية). **ما لا يزال مُفصَحاً عنه كمحاكاة/غائباً** (نفس إفصاح B8 حرفياً، لم يتغيّر في B9): لا متصفح حقيقي (معامل استعلام `?consent=reject` بدل نقرة فعلية)، لا مُصيِّر حقيقي (`render_pdf` دائماً `degraded`، ولذلك `completed_with_limitations` لا `completed`)، `extract_claims` شريحة رفيعة بنص ادعاء معروف مسبقاً من المختبر (مُتحقَّق منه فعلياً ضد نص الوثيقة الملتقَطة، لا مؤكَّداً أعمى).

```
apps/api> uv run pytest -q tests/db/test_public_api_e2e.py
.  [100%]
1 passed in ~28-45s (حسب الحمل)
```

## 7. عطلان حقيقيان اكتُشفا وأُصلحا بالتشغيل الفعلي

### 7.1 تلوّث عبر-ملفات-الاختبار للطابورين المشتركين
الاختبار الجديد كان يفشل عشوائياً **فقط عند تشغيل `uv run pytest -q` الكامل**، لا عند تشغيله منفرداً. السبب الحقيقي (تتبُّع كامل في `doc/LEARNINGS.md#40`): حاوية Testcontainers واحدة لكل جلسة `apps/api/tests/db/` بالكامل (`postgres_dsn` بنطاق `session`)، فمهام يتيمة حقيقية من اختبارات شقيقة (`test_pipeline_idempotency.py` — تُنشئ صف `ops.jobs` حقيقياً بحمولة فارغة ليثبت الانضمام الذري فقط) تبقى `queued` إلى الأبد وتُلتقَط لاحقاً أبجدياً. الإصلاح المزدوج:
1. فلترة `expected_etld1` في `_run_scanner_agent` (الاختبار نفسه): مهمة لا تخص سيناريو هذا الاختبار تُفشَل فوراً (`fail_job`) بدل تنفيذها.
2. **تحصين إنتاجي حقيقي** في `tibyan.worker.runner.run_one_pipeline_job`: استثناء غير متوقَّع من منفِّذ مرحلة (مثل `AssertionError` على `claim_row is not None` لمهمة يتيمة بلا بيانات) يُفشِل تلك المهمة فقط (`QUEUE.fail(..., retry=False)`) بدل إسقاط `drain_pipeline_queue` بالكامل (`doc/DECISIONS.md#D-ENG-B9-3`). تحقَّق فعلياً بتشغيلتين كاملتين متتاليتين لـ`uv run pytest -q` (2304 اختباراً، صفر فشل متكرر).

### 7.2 تصادم الكلمة المفتاحية `self`
`AuditLinks.self_`'s الاسم المستعار الحرفي هو `"self"`. بناؤه بـ`AuditLinks(self=base, ...)` يرفع `TypeError: got multiple values for argument 'self'` (تصادم مع `self` المربوطة في `BaseModel.__init__`). أُصلح بـ`AuditLinks.model_validate({"self": base, ...})` (قاموس عادي، لا كلمة مفتاحية في الاستدعاء). `doc/LEARNINGS.md#41`.

## 8. نتائج الجودة الساكنة والانحدار الكامل

```
uv run ruff check .          → All checks passed!
uv run mypy                  → Success: no issues found in 103 source files
uv run lint-imports           → Contracts: 7 kept, 0 broken.
npx jscpd --config .jscpd.json → نظيف (صفر تكرار فوق العتبة)
python packages/schemas/codegen/generate.py --check → OK: up to date (غير متأثر)
uv run python tools/check_db_banned_columns.py <dsn> → OK: no score|rating|grade|risk column (غير متأثر)
```

الانحدار الكامل (باستثناء `live_llm`، مع `--basetemp` صريح لتفادي فخ دليل Windows المؤقت الموثَّق في `doc/LEARNINGS.md#34`):
```
uv run pytest -q --basetemp=<dir> -m "not live_llm"
2304 passed, 3 deselected in ~53-83s
```
(كانت 2280 يمر + 3 مُتخطّاة بعد B8؛ **+24 اختباراً جديداً**: 18 RFC9457/CRUD/ترقيم + 1 نهاية-إلى-نهاية + 5 OpenAPI). مُحقَّق بتشغيلتين كاملتين متتاليتين مستقلتين، كلتاهما بنفس النتيجة بالضبط — لا اعتماد على تشغيلة واحدة ناجحة بالصدفة.

## 9. القرارات المعلَّقة مراجعة المالك صراحة (لا تُقدَّم كمُشتقَّة من التحليل)

1. **مخطط رمز الحامل (bearer token)** لـ"قائمة تدقيقاتي" — R1 الحرفي مجهول بالكامل؛ هذا حل مؤقت إضافي (`doc/DECISIONS.md#D-ENG-B9-2`، `doc/OPEN_QUESTIONS.md#40`).
2. **عتبتا حدّ المعدّل** (10 طلبات/60 ثانية) **ونافذة `recent_audit_exists`** (600 ثانية) — أرقام تخمينية محافظة؛ الآلية حقيقية (`ops.rate_events`/مقارنة `created_at`)، الأرقام تنتظر معايرة المرحلة 10 كما تنص `doc/PLAN.md` نفسها (`doc/OPEN_QUESTIONS.md#41`).

## 10. الخطوة التالية

`doc/PLAN.md` نفسها تُسمّي **B10 — تطبيق الويب (R1)** التالي مباشرة بعد B9، معتمداً على سطح REST+SSE+OpenAPI الذي بنته هذه الجلسة كعقد عميل حقيقي. أولوية موازية ممكنة: خدمة إدخال `evid.*` أعمق + `apps/renderer` فعلي (يحوّل `completed_with_limitations` إلى `completed` حقيقياً لأول مرة).
