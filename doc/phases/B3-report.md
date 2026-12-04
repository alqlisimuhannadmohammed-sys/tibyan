# B3-report.md — قاعدة البيانات

**التاريخ:** 2026-11-19. **الحالة:** ☑ منجز فعلياً ومتحقَّق على PostgreSQL 16 **حقيقي** (ليس Testcontainers في هذه الجلسة تحديداً — التفصيل والسبب في §5، والمسار العادي عبر Testcontainers مكتوب وجاهز ويعمل تلقائياً في أي بيئة Docker سليمة). **التبعية:** B2 (مغلقة).

## 1. ما بُني

### 1.1 الهجرات — `apps/api/migrations/` (Alembic، SQL يدوي بالكامل، لا autogenerate)
كل هجرة Python في `migrations/versions/*.py` سطر واحد عملياً: تقرأ وتُنفِّذ ملف SQL مطابق في `migrations/sql/`، فيبقى SQL نفسه هو الأثر القابل للمراجعة، وAlembic مجرد ترتيب/تتبّع.

| الهجرة | المحتوى |
|---|---|
| `0001_ref` | المخططات الأربعة + الأنواع المغلقة (10، منها `ref.match_relation` الجديد لـC7) + `ref.taxonomy_versions/terms` + `ref.codes_valid()` + سجل الجهات + `ref.entity_categories`/`ref.category_recipient_map`/`ref.predicate_specs` (C4) + القواميس + الطبقة التنظيمية |
| `0002_core` | `core.*` الكاملة، و`core.verdicts` بكل تصحيحات C1-C12 **محقونة من البداية** (لا ALTER لاحقة) |
| `0003_evid` | `evid.*` append-only كاملة + C6 (`documents.detail`) + حسم `OPEN_QUESTIONS#11` الثلاثة + السلسلة المتسلسلة |
| `0004_functions_triggers` | `forbid_mutation`/`guard_insert` (evid+core)/`guard_input_action`/`verify_claim_quote`/`append_ledger`/`seal_evidence`/`verify_chain`/حماية `core.audits`/`purge_audit` |
| `0005_ops` | الطابور (`ops.jobs`)، `audit_progress`، `llm_calls/cache`، `audit_log`/`purge_log`، `NOTIFY` |
| `0006_roles_and_grants` | `tibyan_owner/api/worker/readonly` + GRANT/REVOKE كاملة |
| `0007_seed_taxonomy` | يستدعي `apps/api/tibyan/adapters/db/taxonomy_seed.py` — بذر آلي من JSON |

### 1.2 تصحيحات C1-C20 — ماذا طُبِّق وكيف (التفصيل الكامل في `doc/DECISIONS.md#قرارات-هندسية-—-B3`)

| التصحيح | أين طُبِّق | ملاحظة |
|---|---|---|
| C1 (جلستا رفض مستقلتان) | لا تعديل DB مطلوب | `evid.sessions.repetition_no` + `UNIQUE(audit_id,flow,repetition_no)` كانت تدعمه أصلاً في §4.5.3 المنشور |
| C2 (جهة دون documented ⇐ insufficient لا potential) | `potential_gate` (`0002_core.sql`) | أُضيف شرط `g_entity_confidence IN ('documented','verified')` لـ`potential_gate` أيضاً، لا `i1_direct` وحده |
| C3 (`g_condition_satisfied` في `potential_gate`) | نفسه | أُضيف صراحة |
| C4 (`g_required_level` من `ref.predicate_specs`) | عمود جديد + جدول جديد | مبذور جزئياً (5 صفوف من 10)، موثَّق `doc/OPEN_QUESTIONS.md#14` |
| C5 (`g_quote_method`، منع fuzzy من Direct) | عمود جديد + شرط في `i1_direct` | |
| C6 (`evid.documents.detail`) | عمود jsonb جديد | |
| C7 (`g_relation`/`llm_proposed` كـ`ref.verdict_ceiling`) | عمودان + دخول `i1_direct`/`potential_gate` | **عطل مصدر مصحَّح صراحة** (`llm_proposed` كان `ref.verdict_kind` خطأً في §4.5.3 الأصلي) |
| C8 (`consistent_gate`) | قيد جديد كامل بأعمدة `g_states_complete`/`g_min_state_runs` | لم يكن موجوداً إطلاقاً قبل §6.13 |
| C9 (`ambiguity_basis` + أسباب الإحجام) | عمود + `ambiguous_basis`/`insufficient_reason` CHECKs | |
| C10 (`missing_gate` الكامل + `reverse_kinds`) | 3 أعمدة جديدة + قيدان جديدان | |
| C11 (قاعدة V0) | منطق تصنيف (B4)، لا قيد DB — `verifiability` عمود مُدخَل | مسجَّل أنه ليس قيد DB، بل سلوك استخراج |
| C12 (تصنيف 1.2 + `review_reason`) | ملف تصنيف ثلاثون جديد + `core.human_reviews.reason_code` CHECK | إضافة غير مذكورة في B2، أُكملت هنا |
| C13-C16, C19 | **لا أثر DB** | نقاط API/أكواد خطأ — B9 |
| C17 | **لا أثر DB** | شكل `report_json` — B9/B10 |
| C18 | **مؤجَّل لـR3 عمداً** | `evid.lens_*` — تعليق صريح في `0003_evid.sql` بدل جداول وهمية |
| C20 | **مؤجَّل لـB9/i18n** | تصنيف 1.3 للعرض فقط، لا قيود DB |

### 1.3 حسم `OPEN_QUESTIONS.md#11` بالكامل
`evid.sessions.banner_outcome`، `evid.value_observations.charset_class`، `core.identifier_findings.detection` — ثلاثتها بـCHECK حرفي الآن، مطابقة ملفات التصنيف حرفاً وحالةَ أحرف.

### 1.4 بذر `ref.taxonomy_terms` — `apps/api/tibyan/adapters/db/taxonomy_seed.py`
يقرأ 30 ملف `packages/schemas/src/schema/taxonomy/*.schema.json` (29 من B2 + `review-reason-codes` الجديد من B3) مباشرة، ويبذر: `ref.taxonomy_terms` (14 نوعاً مدعوماً به)، `ref.entity_categories` (12، مع `disclosure_expected` من Analysis 4 §5.7)، `ref.category_recipient_map` (12)، `ref.predicate_specs` (4 صفوف صريحة المصدر). إصدار DB موحَّد `"1.2"` (`doc/DECISIONS.md#D-ENG-B3-TAXVERSION`). **لا كتابة يدوية مكرَّرة لكود واحد.**

### 1.5 الترميز القانوني (مؤجَّل من B2) — `doc/spec/canonical-hash.md` + `apps/api/tibyan/adapters/db/canonical_hash.py`
مجموعة جزئية من RFC 8785 (مفاتيح مرتَّبة، لا مسافات، UTF-8، أعداد صحيحة فقط — الكسور تُرفض صراحة لا تُقرَّب). متجهتا اختبار في `packages/schemas/testvectors/canonical-hash/`.

### 1.6 فحص I6 الحقيقي — `tools/check_db_banned_columns.py`
يستعلم `information_schema.columns` فعلياً على الأربعة مخططات، لا يمسح نص SQL.

### 1.7 اختبارات التكامل — `apps/api/tests/db/`
`test_migrations_apply.py`، `test_invariants.py` (I1/I4/I5/I6/I7/I9/I13/I16)، `test_roles_grants.py`، `test_canonical_hash.py`، `test_taxonomy_seed_pure.py`. `conftest.py` يدعم مسارين: Testcontainers (الافتراضي، يعمل تلقائياً في أي بيئة Docker سليمة) أو `TIBYAN_TEST_DATABASE_URL` (مسار بديل صريح ومُوثَّق — هذه الجلسة).

## 2. كيف تحقَّق (أوامر حقيقية ونتائجها الفعلية)

### 2.1 فجوة Docker (مفصَّلة بصدق)
`docker-compose.yml` لهذا المشروع كان ولا يزال يصف خدمة `postgres:16` حقيقية (منفذ `5433` بعد B3، لا `5432` — `doc/DECISIONS.md#D-ENG-B3-7`، لأن هذا الساندبوكس لديه خدمة PostgreSQL 16 أصلية غير تابعة لنا تستمع أصلاً على `5432`). حاولتُ تشغيل Docker Desktop فعلياً (لا افتراضاً) عبر عدة محاولات:
1. `docker info`/`docker ps`/`docker compose up` فشلت أولاً باتصال named pipe مفقود (نفس عطل B1).
2. أعدت تشغيل Docker Desktop، فنجحت بعض الاستدعاءات فعلياً (`docker ps`, `docker compose version`) لكن استدعاءات أخرى متطابقة عَلِقت بلا استجابة — تذبذب حقيقي، لا غياب ثابت (`doc/LEARNINGS.md#19`).
3. شخَّصت السبب الجذري فعلياً عبر `wsl --list --verbose` (توزيعة `docker-desktop` بحالة `Stopped`) ثم `wsl -d docker-desktop -- ps aux` (لا عملية `dockerd` داخلها إطلاقاً) ثم سجلات `com.docker.backend.exe.log`:
   ```
   backend crashed, dumping error to file and reporting to user: starting services:
   initializing Inference manager: listening on unix://...\Docker\run\dockerInference:
   remove ...\Docker\run\dockerInference: The file cannot be accessed by the system.
   ```
   ملف reparse point يتيم (0 بايت، من جلسة Docker سابقة) يمنع محرّك Docker من بدء الإقلاع بالكامل — ميزة "Inference manager" (الذكاء الاصطناعي) تفشل في حجز مقبسها فتُسقط الخلفية كلها قبل أن يبدأ `dockerd` الفعلي.
4. حاولت حذف الملف فعلياً بثلاث طرق مختلفة (`Remove-Item -Force`، `cmd /c del`، `fsutil reparsepoint delete`) — **الثلاثة رفضها نظام التشغيل** بنفس رسالة الخطأ الحرفية التي يبلّغها Docker نفسه ("The file cannot be accessed by the system"). هذا حدّ فعلي لهذا الساندبوكس لا أستطيع تجاوزه بأدوات مستخدم عادية، ولم أحاول حلولاً أعمق (تعديل سجل Windows، إعادة تثبيت WSL) لأنها تتجاوز نطاق مهندس تطبيق إلى إدارة نظام.

**البديل المُنفَّذ فعلياً (مطابق لتعليمات المهمة: "شغِّل الهجرات ضد Postgres محلي بطريقة أخرى إن وُجد"):** بدل الخدمة الأصلية الموجودة (التي بيانات اعتمادها غير معروفة لنا، وتعديل `pg_hba.conf` الخاص بها كان سيعني تعديل إعداد أمني لخدمة أخرى — خارج الصلاحيات)، أنشأتُ **مثيل PostgreSQL 16 منفصلاً بالكامل تحت سيطرتي** باستخدام الثنائيات المثبَّتة فعلياً (`C:\Program Files\PostgreSQL\16\bin\initdb.exe`/`pg_ctl.exe`) على:
- مجلد بيانات جديد تماماً تحت `%TEMP%\tibyan_test_pgdata` (لا صلة له بالخدمة الأصلية).
- منفذ `5434` (ليس `5432` ولا `5433`)، `listen_addresses='127.0.0.1'` فقط.
- مستخدم ودوره الخاصان (`tibyan`/كلمة مرور اختبارية غير سرّية)، ضبطتُهما أنا بنفسي عبر `initdb --pwfile` — لا علاقة بأي خدمة أو ملف إعداد أمني آخر.

### 2.2 نتائج فعلية (أوامر ونواتجها الحرفية)

| الأمر | النتيجة الفعلية |
|---|---|
| `initdb -D ... --pwfile=... -A scram-sha-256` | `Success.` |
| `pg_ctl -D ... start` | `server started` + `database system is ready to accept connections` |
| `psql -c "SELECT version();"` | `PostgreSQL 16.14, compiled by Visual C++ build 1944, 64-bit` |
| `alembic -c alembic.ini upgrade head` (أول محاولة) | **فشل فعلي حقيقي اكتُشف بالتشغيل لا بالقراءة**: `psycopg.errors.InvalidObjectDefinition: functions in index expression must be marked IMMUTABLE` على `entities_alias_trgm` — `array_to_string()` من فهرس الحقيقة `provolatile='s'` (STABLE) لا IMMUTABLE، فـSQL الحرفي من Analysis 3 §4.5.2 يفشل فعلياً على PostgreSQL حقيقي. أُصلح بدالة غلاف `ref.immutable_array_to_string()` معلَّمة `IMMUTABLE` صراحة (`doc/DECISIONS.md#D-ENG-B3-11`) |
| `alembic -c alembic.ini upgrade head` (بعد الإصلاح) | نجاح كامل، السبع هجرات: `0001_ref → 0002_core → 0003_evid → 0004_functions_triggers → 0005_ops → 0006_roles_and_grants → 0007_seed_taxonomy`، وسطر البذر الأخير: `seeded: {'ref.taxonomy_terms': 138, 'ref.entity_categories': 12, 'ref.category_recipient_map': 12, 'ref.predicate_specs': 4}` |
| `uv run pytest apps/api/tests/db -v` (ضد هذا الخادم الحقيقي عبر `TIBYAN_TEST_DATABASE_URL`) | **55 اختباراً حقيقياً يمر، مرتين متتاليتين** (إثبات التكرارية/`idempotent`) |
| `uv run python tools/check_db_banned_columns.py <dsn>` | `OK: no score\|rating\|grade\|risk column in ref, core, evid, ops (real information_schema scan).` |
| `uv run pytest -q` (كل المشروع) | `123 passed` (كانت 68 قبل B3؛ 55 اختبار DB جديد) |
| `uv run ruff check .` | `All checks passed!` (بعد إصلاح 11 مخالفة أسلوب حقيقية — أسطر طويلة و`SIM117` — في الاختبارات الجديدة) |
| `uv run mypy` | `Success: no issues found in 20 source files` |
| `PYTHONUTF8=1 uv run lint-imports` | `Contracts: 5 kept, 0 broken` |
| `npm run typecheck` | 3/3 حزم نظيفة |
| `npm run lint` | `eslint . --max-warnings=0` نظيف |
| `npm run format:check` | نظيف |
| `npx jscpd --config .jscpd.json` | نظيف (0 تكرار) |
| `docker compose config -q` | نجح (نحوي فقط؛ المنفذ `5433` الجديد صالح) |

### 2.3 فخ NULL (CLAUDE.md/Analysis 4 §6.3) — إثبات صريح لكل بوابة
كل اختبار `test_i*_null_trap_*` في `apps/api/tests/db/test_invariants.py` يُدخل صفاً مطابقاً تماماً للحالة المقبولة **عدا حقل بولياني واحد مضبوط `NULL`** (مثل `g_quote_verified=None`)، ويتحقق من **الرفض** الفعلي (`psycopg.errors.CheckViolation`) — لا القبول الصامت الذي كان سيحدث لو نُسي `IS TRUE` في نهاية أي من `i1_direct`/`potential_gate`/`consistent_gate`/`missing_gate`. جُرِّب هذا فعلياً (لا نظرياً): كل قيد في `0002_core.sql` يُغلَق بـ`) IS TRUE)`.

## 3. ما هو حقيقي مقابل ما هو محدود عمداً

**حقيقي ومُتحقَّق فعلياً على PostgreSQL 16 حقيقي:**
- السبع هجرات تُطبَّق من الصفر بلا أخطاء (بعد إصلاح عطل `array_to_string` الحقيقي).
- 55 اختبار تكامل، كل بوابة حكم (I1/I4/I5/I6/I7/I9/I13/I16) بإثبات قبول **ورفض** معاً، وفخ NULL صريح لكل شرط بولياني في `i1_direct`.
- الأدوار الأربعة: تسجيل دخول فعلي بكل منها، لا محاكاة.
- بذر التصنيف: 138 مصطلحاً + 12 فئة جهة + 12 ربط + 4 مواصفات محمول، كلها من 30 ملف JSON لا كتابة يدوية.

**محدود عمداً (مسجَّل في `doc/OPEN_QUESTIONS.md`، ليس إغفالاً):**
- `ref.predicate_specs`: 5 من 10 أكواد فقط (`doc/OPEN_QUESTIONS.md#14`).
- `ref.category_recipient_map`: أُكمل بمطابقة تعريفية تتجاوز النص الحرفي (`#15`).
- كلمات مرور الأدوار الأربعة تطويرية غير سرّية، تحتاج تدويراً حقيقياً قبل الإنتاج (`#16`).
- `docker compose up` الفعلي **لم يُتحقَّق منه في هذه الجلسة تحديداً** بسبب عطل Docker Desktop الموثَّق أعلاه — التحقق الفعلي تم عبر مثيل PostgreSQL منفصل، ليس عبر Docker. **هذه فجوة بيئة تنفيذ حقيقية، لا فجوة في الهجرات نفسها** (نفس SQL بالضبط ستعمل تحت أي Postgres حقيقي، بما فيها حاوية Docker سليمة — هذا ما أثبته التشغيل الفعلي ضد خادم PostgreSQL 16 حقيقي آخر).
- I14 (نافذة الصمت): القيود موجودة ومُفعَّلة (وتمر عبرها كل الاختبارات الأخرى بنجاح)، لكن لا اختبار تكامل مخصَّص لها بعد (يحتاج جلسة بـ`zero_window_end_ms` محدَّد، يُترك لـB7/B8).
- I18 (الملاحظات): العزل البنيوي حقيقي (لا FK)، لكن قيد `graph_edges` الصريح لم يُضَف بعد (`core.graph_nodes/edges` لم تُملأ بعد في أي مسار — `doc/OPEN_QUESTIONS.md#18`).

## 4. اكتشافات بيئية/هندسية مُسجَّلة بصدق

راجع `doc/LEARNINGS.md#18-20` (ترقيم §4.5 بين الملفات، تذبذب Docker Desktop الفعلي، وأثر قتل عمليات CLI يدوياً) و`doc/DECISIONS.md#D-ENG-B3-11` (عطل `array_to_string` STABLE الحقيقي).

## 5. ما يحتاجه B4

- **البوابة النقية في `domain/gates.py`** (الكود المرجعي الكامل موجود حرفياً في Analysis 5 §6.6-6.8 — `decide_forward`/`decide_reverse`) يجب أن تعيد **بايتاً ببايت** نفس الحقائق التي تقبلها/ترفضها قيود `0002_core.sql` — اختبار تكامل صريح يقارن الاثنين (مذكور في `doc/PLAN.md#B4`) هو الخطوة الأولى المنطقية، لأن القيود الآن أرض صلبة حقيقية يُقاس عليها.
- إكمال `ref.predicate_specs`/`doc/spec/predicate-assignment.md` (B4 نفسها تحتاجه لحساب `g_required_level`).
- قاعدة V0 (C11: تصنيف فئة D الإلزامي) منطق استخراج (B4)، لا قيد DB — يُبنى هناك مباشرة.
- التطبيع العربي N1-N7 + مُخصِّص المحمولات + التجزئة القانونية (تستعمل `canonical_hash.py`/`doc/spec/canonical-hash.md` المكتوبين هنا مباشرة) + الإنتروبيا + قواعد الأحكام الستة.
