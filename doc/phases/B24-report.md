# B24-report.md — كاتب الأدلة الحقيقي لإغلاق فجوة BEH-06/07/08

**تاريخ:** 2026-11-21. **ليست بنداً مستقلاً من كتالوج Analysis 1 §2.3** — امتداد تنفيذي مباشر لـB20، يغلق `doc/OPEN_QUESTIONS.md#75` ("لا ربط بين `tibyan.domain.identifiers.classify_identifiers`/`tibyan.domain.event_strength.classify_event_strength` وأي مرحلة worker حقيقية بعد — صفر نقطة استدعاء") حسب نص `doc/phases/B19-B20-report.md` نفسه.

## 1. ما كان موجوداً فعلياً قبل هذه الجلسة (تحقَّق منه بالقراءة المباشرة)

- `tibyan_scanner.capture.browser_session.run_browser_session` (B19/B20 الأولى/الثانية): التقاط Chromium/CDP حقيقي محمي بـI8، يعيد `BrowserCapturedSession` (أحداث شبكة + سلاسل مُبادِر BEH-04 + كوكيز/تخزين مُنقَّحة I7 + نتيجة جدار البوت BEH-11) — حقيقي ومُختبَر، **بلا أي مستهلك له خارج الاختبارات**.
- `tibyan.domain.identifiers.classify_identifiers` (BEH-06/07) و`tibyan.domain.event_strength.classify_event_strength` (BEH-08) (B20): دالتان نقيتان حقيقيتان، تغطية اختبار شاملة (itertools.product/عشوائية مُبذَّرة)، **بلا نقطة استدعاء worker حقيقية**.
- `core.identifier_findings`/`core.event_analysis` (B2/B3): جدولان حقيقيان، أعمدتهما مطابقة لمدخلات/مخرجات الدالتين أعلاه حرفياً (حُقِّق بقراءة `apps/api/migrations/sql/0002_core.sql` مباشرة)، **بلا كاتب واحد منذ إنشائهما**.
- `packages/schemas/src/schema/capture-bundle.schema.json`: مخطط `CaptureBundle` كامل (job_id/audit_id/node_id/.../sessions/events/value_observations/...)، موجود منذ B2، **لا مُنتِج حقيقي واحد له قبل هذه الجلسة** (`doc/OPEN_QUESTIONS.md#73`).
- `tibyan.agent_api.stage_hooks.on_job_completed`: المسار الوحيد الموجود هو "الشريحة الرفيعة" من B8 — حزمة ad hoc (`matches_recipient`/`tracker_host`/...) لا تطابق شكل `CaptureBundle` إطلاقاً، ليست مُتحقَّقة بأي مخطط.
- `tibyan.worker.dag.STAGE_DEPS`/`tibyan.worker.stages.STAGE_EXECUTORS`: لا وجود لأي مرحلة باسم `analyze_behavior` أو ما يعادلها.

## 2. ما بُني فعلياً

### 2.1 `tibyan_scanner.capture.bundle.build_capture_bundle` (جديد)
يحوّل `BrowserCapturedSession` واحدة إلى `dict` مطابق لمخطط `CaptureBundle` حرفياً (مُتحقَّق فعلياً ضد المخطط الخام عبر `jsonschema`/`referencing`، لا افتراضاً)، موقَّعاً Ed25519 حقيقياً بهوية العقدة (`tibyan_common.signing.NodeIdentity`). `documents`/`input_actions`/`artifacts` فارغة حقيقياً (لا اختراع — هذا المسار لا يجلب وثيقة ولا يُجري إدخالاً). حقل تمييز جديد `capture_kind="browser_v1"` (اختياري، افتراضه `static_fetch` للتوافق الرجعي — توسيع إضافي بحت لمخطط `capture-bundle.schema.json`).

**حدّ استنتاج حقيقي مُفصَح عنه (اكتُشف أثناء البناء، `doc/OPEN_QUESTIONS.md#80`):** سجل وقائع I8 (`egress_proxy.ProxiedRequestEvent`) لا يحمل URL كاملاً لحركة HTTPS (نفق `CONNECT` لا يكشف ما بعده)، بينما سلاسل مُبادِر BEH-04 (`CapturedRequestInitiator`) مفتاحة بـURL الطلب الدقيق من CDP. الوحدة تربطهما تقريبياً (أول-فالأول لكل `target_etld1` مشترك) — دقيقة حين تُجري الجلسة طلباً واحداً فقط لكل طرف ثالث (صحيح في كل سيناريوهات المختبر اليوم)، تقريبية في حالات أخرى.

### 2.2 `tibyan.adapters.db.evidence_ingest.insert_browser_capture` (جديد)
الكاتب الحقيقي لـ`evid.events`/`evid.value_observations` من حزمة `browser_v1`: `row_hash` محسوب من الأعمدة الدلالية الحقيقية عبر `tibyan.adapters.db.canonical_hash.row_hash` (كما يفعل كل كاتب `evid.*` آخر في الوحدة)، صف حقيقي واحد لكل حدث/ملاحظة مرصودة فعلياً — لا صف "لم يحدث شيء" مُصطنَع. `seq` يُسنَد خادمياً (1-based لكل جدول لكل جلسة) بدل الثقة بما يرسله الماسح، تجنُّباً لتعارض `UNIQUE(session_id, seq)` بين حزمتين متزامنتين نظرياً.

### 2.3 `tibyan.worker.stages.run_analyze_behavior` (مرحلة DAG جديدة، `analyze_behavior`)
تقرأ `evid.value_observations`/`evid.events` الحقيقية لهذه المراجعة (مع `evid.sessions.flow`/`repetition_no` لبناء `session_label`)، تبني `IdentifierObservationFacts`/`EventStrengthFacts` الحقيقية، تستدعي `classify_identifiers`/`classify_event_strength` غير المعدَّلتين إطلاقاً، وتكتب `core.identifier_findings` (صف واحد لكل `vo_id` ينتمي لفتحة أنتجت حكماً — لا لكل فتحة، فالجدول امتداد 1:1 حقيقي لـ`evid.value_observations`) و`core.event_analysis` (صف واحد لكل `event_id`).

**قراءات هندسية مُعلَنة صراحة في docstring الدالة نفسها (`doc/DECISIONS.md#D-ENG-B24-4`):**
- `party_relation` = `target_etld1 == own_etld1` فقط (لا كشف CNAME-cloaking اليوم).
- `phenomenon_key`'s عنصر "class" يُقرأ كـ`ref.event_type` (عمود `type`).
- `durable_storage` = عضوية `source_kind` في `{cookie_jar, local_storage, session_storage}`.
- `documented_behavioral_fields_present` ثابتة `False` (لا قاموس حقول سلوكية موثَّقة مبنيّ بعد).
- `ref.known_identifier_names` فارغة دائماً (`known_names={}`) — فجوة بذر سابقة (`#74`)، لم تُلمَس.

موضعها في DAG: تعتمد على `enrich_entities` (تحتاج `core.audit_entities.confidence` للفرع E1)، وتسبق `match`/`gate` بلا أي تأثير عليهما اليوم (لا `tibyan.domain.predicates` يقرأ مخرجاتها) — إضافية بحتة، مُثبَت بعدم تغيير أي اختبار/سلوك قائم.

### 2.4 `tibyan.agent_api.stage_hooks.on_job_completed`
يتفرّع على `bundle.get("capture_kind") == "browser_v1"`: إن كانت الحزمة حقيقية browser_v1 يستدعي `insert_browser_capture` ويقرأ `banner_outcome` الحقيقي من الجلسة لتحديد `bot_wall_detected` (BEH-11، بدل حقل منفصل غير موجود في المخطط)؛ وإلا يستمر على المسار الرفيع القديم بلا أي تغيير — مُثبَت بعدم تعديل منطقي في `test_s1_honors_reject_through_the_full_real_b8_pipeline`.

## 3. الاختبارات الحقيقية الجديدة

| الملف | ما يثبته | نُفِّذ فعلياً في هذه الجلسة؟ |
|---|---|---|
| `apps/scanner/tests/test_capture_bundle.py` | `build_capture_bundle` من جلسة Chromium حقيقية يطابق المخطط الخام (`jsonschema`)، I7 canary، التوقيع | ✅ **نعم، بمتصفح Chromium حقيقي فعلياً** (`1 passed in 5.64s`) |
| `apps/api/tests/db/test_analyze_behavior_db.py` | `run_analyze_behavior` الكامل: `PERSISTENT_USER_ID` عبر جلستين، `NOT_IDENTIFIER`، `client_blocked`، E1 الجهة الموثَّقة، تكرار (idempotency)، كل أصناف الـcharset المرشَّحة | ☐ لا — يحتاج PostgreSQL حقيقي (غير متاح هذه الجلسة) |
| `apps/api/tests/db/test_evidence_ingest_browser_capture_db.py` | `insert_browser_capture` وحده: صفوف حقيقية، I9 (seal/verify_chain)، رفض UPDATE | ☐ لا — نفس السبب |
| `apps/api/tests/db/test_b24_browser_capture_pipeline_e2e.py` | نهاية-إلى-نهاية حقيقية: 4 جلسات Chromium حقيقية → بروتوكول `/agent/v1` حقيقي → خط أنابيب كامل → `core.identifier_findings`/`core.event_analysis` حقيقيان | ☐ لا — يحتاج Chromium **و**PostgreSQL معاً؛ Chromium متاح، PostgreSQL غير متاح |

كل الملفات الثلاثة الأخيرة تتبع نفس انضباط `DOCKER_AVAILABLE`/Chromium-skip الموجود مسبقاً في المشروع (`apps/api/tests/db/conftest.py`، `test_capture_browser.py`) — تُتخطّى تلقائياً لا تُزيَّف.

## 4. عطل بيئة حقيقي اكتُشف وأُصلح أثناء هذه الجلسة — `pytestmark` الخام في `conftest.py` لا يُطبَّق فعلياً

أثناء تشغيل الانحدار الكامل لأول مرة، أكثر من 90 اختباراً في `apps/api/tests/db/` (وبعضها في `lab/tests/`/`apps/api/tests/`) أخفقت بـ`ERROR` حقيقي (`docker.errors.DockerException: ... npipe:////./pipe/dockerDesktopLinuxEngine`) بدل التخطي النظيف الموثَّق في `CLAUDE.md`/`doc/OPEN_QUESTIONS.md`. السبب الجذري: `apps/api/tests/db/conftest.py`'s `pytestmark = pytest.mark.skipif(...)` مُعرَّف على مستوى الوحدة، لكنه **لا يُطبَّق تلقائياً** على ملفات الاختبار الشقيقة التي لا تُعيد تعريفه بنفسها (أكثر من نصف ملفات المجلد) تحت `--import-mode=importlib` (`pyproject.toml`). ملفات تُعيد تعريف `pytestmark` بنفسها (`test_lab_pipeline_e2e.py` وغيرها) كانت تتخطّى بشكل صحيح دائماً — الفجوة خاصة بالملفات التي تعتمد على `conftest.py` وحده.

**الإصلاح:** خطّاف `pytest_collection_modifyitems` حقيقي في `conftest.py` نفسه، يُطبِّق علامة `skip` على كل عنصر مُجمَّع **داخل مجلد هذا الـconftest تحديداً** (تصفية صريحة بـ`item.path`، لأن الخطّاف يستقبل عناصر الجلسة *كلها* لا عناصر هذا المجلد فقط — خطأ أول وقع فيه هذا الإصلاح نفسه قبل تصحيحه فوراً، `doc/LEARNINGS.md#71`). مُثبَت: `apps/api/tests/db/` بالكامل (161 اختباراً) يتخطّى نظيفاً الآن حين PostgreSQL غير متاح، بلا أي ERROR.

هذا عطل حقيقي **موجود قبل هذه الجلسة** (لم يُكتشف في جلسات سابقة لأن PostgreSQL كان متاحاً فعلياً فيها غالباً)، غير مرتبط مباشرة بمهمة B24 لكنه وُجد أثناء محاولة تشغيل اختباراتها الجديدة فعلياً — أُصلح لأنه كان سيُخفي عشرات الاختبارات الحقيقية القائمة خلف ERROR غير مفيد.

## 5. فجوتان حقيقيتان جديدتان اكتُشفتا أثناء بناء اختبار النهاية-إلى-النهاية

1. **(`doc/OPEN_QUESTIONS.md#81`) الالتقاط الحقيقي يلتقط الكوكيز/التخزين بلقطة واحدة فقط لكل جلسة** (`context.cookies()` مرة واحدة بعد نهاية التنقّل، بلا إعادة تحميل داخل الجلسة) — شرط BEH-06's "ثابتة داخل الجلسة (>= 2 ملاحظة بزمنين مختلفين)" لا يتحقق بنيوياً أبداً من هذا المسار، فـ`PERSISTENT_USER_ID` لا يُثبَت إلا من صفوف مُدرَجة يدوياً (كما في `test_analyze_behavior_db.py`)، لا من مسار التقاط حقيقي.
2. **(`doc/OPEN_QUESTIONS.md#82`) `fp_key_hex` الذي يُعيده `/jobs/claim` (`tibyan.agent_api.server`) لا يزال قيمة ثابتة افتراضية (`"00"*32`)** — لا توليد/توزيع `fp_key` حقيقي لكل مراجعة عبر البروتوكول اليوم. اختبار النهاية-إلى-النهاية يتجاوزها محلياً (`FpKeyScope` واحد مُحتفَظ به عبر كل الجلسات الأربع داخل الاختبار نفسه)، لكن هذا لا يحل فجوة الإنتاج الحقيقية.

كلاهما فجوتان **خارج نطاق B24 المُعلَن** (`doc/DECISIONS.md#D-ENG-B24-1/6`) — لم يُحاوَل حلهما هنا، مُسجَّلتان بصدق فقط.

## 6. الانحدار الكامل (كل رقم أُعيد تشغيله فعلياً اليوم)

- `uv run pytest -q -m "not live_llm"`: **3719 يمر + 161 يتخطّى + 3 مُستبعدة** (صفر FAILED، صفر ERROR). المقارنة بخط الأساس (B19/B20 الثانية، PostgreSQL متاح حينها): 3870 يمر + 3 مُتخطّاة. الفرق (3870-3719=151 أقل يمر، 161-3=158 أكثر يتخطّى) يعود **بالكامل** لتخطّي اختبارات `apps/api/tests/db/`/`lab/tests/` المرتبطة بـPostgreSQL (غير متاح في بيئة تنفيذ هذه الجلسة تحديداً — `docker.errors.DockerException`، مُتحقَّق مباشرة بمحاولة `docker info`/`docker compose up -d postgres` فعلياً، كلاهما فشل باتصال npipe)، زائد 9 اختبارات DB جديدة من B24 نفسها تُضاف لعِداد "يتخطّى" بدل "يمر".
- `uv run ruff check .`: نظيف.
- `uv run mypy`: نظيف (127 ملفاً).
- `PYTHONUTF8=1 uv run lint-imports`: 7/7 عقود (`api-never-imports-scanner`/`scanner-never-imports-api` ضمنها).
- `python packages/schemas/codegen/generate.py --check`: نظيف (بعد تحديث `capture_kind` + إصلاح vector اختبار `capture-bundle-001.json` الذي كسره تصحيح شكل `initiator_chain` من جلسة سابقة).
- `npm run typecheck` / `npm run lint` / `npm run format:check`: نظيفة.
- `npx jscpd --config .jscpd.json`: صفر تكرار فوق العتبة.
- `npm test` (web): **41 (40 يمر + 1 يتخطّى — نفس اختبار e2e الحقيقي الذي يحتاج PostgreSQL، سبب تخطّيه نفسه)**، extension: **66/66**.
- `tools/check_db_banned_columns.py`: **لم يُشغَّل** — يحتاج DSN حقيقياً غير متاح هذه الجلسة. لا تغيير مخطط قاعدة بيانات في B24 (لا هجرة جديدة)، فلا خطر حقيقي من عدم تشغيله هنا.

## 7. فحص أمني (I6/I7/I9/I12/I18/I19) على الفرق الفعلي

- **I6/I12:** `grep` مباشر لعبارات score/grade/rating/risk/مخالفة/باطل/غرامة/متوافق نظامياً على كل ملف جديد/معدَّل — صفر تطابق حقيقي (التطابقات الوحيدة كانت "degraded"/"grep substring for score" ضمن تعليق يشرح الالتزام، لا مخالفة).
- **I7:** `insert_browser_capture` يكتب `value_fp`/`value_len`/`entropy_millibits`/`charset_class` فقط من حقل `value_fingerprint` (سلسلة hex، لا قيمة خام) — مُثبَت بـcanary حقيقي في `test_capture_bundle.py` (القيم الخام لا تظهر في الحزمة المُسلسَلة) و`test_evidence_ingest_browser_capture_db.py` (لا تظهر في أي عمود `evid.*`).
- **I9:** `insert_browser_capture` يستعمل `row_hash()` لكل صف، نفس نمط كل كاتب `evid.*` آخر؛ `test_evidence_ingest_browser_capture_db.py` يثبت `seal_evidence`/`verify_chain` يقبلان صفوفه، ويثبت رفض `UPDATE` (`InsufficientPrivilege`).
- **I18:** `core.identifier_findings`/`core.event_analysis` بلا أي FK من/إلى `core.verdicts` (مُتحقَّق بقراءة DDL مباشرة — العمودان الوحيدان المرجعيان هما `vo_id`→`evid.value_observations` و`event_id`→`evid.events`/`audit_entity_id`→`core.audit_entities`) — `run_analyze_behavior` لا يكتب لأي جدول مرتبط بالحكم، ولا يُقرأ من `match`/`gate` اليوم (إضافي بحت).
- **I19:** لا فروق ترويسات/`Sec-GPC`/`DNT` جديدة في أي مسار — `run_analyze_behavior` يقرأ فقط صفوفاً مكتوبة مسبقاً، لا يُصدر طلب شبكة جديداً.

## 8. اعتمادية جديدة؟ هجرة جديدة؟

لا اعتمادية Python/TS جديدة. لا هجرة Alembic جديدة (الجداول/الأعمدة المستعمَلة كلها من B2/B3). التعديل الوحيد غير-كودي هو حقل `capture_kind` الاختياري الجديد في `capture-bundle.schema.json` (كودجِن أُعيد توليده، `--check` نظيف) وتحديث متجهة اختبار واحدة (`capture-bundle-001.json`) لتعكس شكل `initiator_chain` الكائني الصحيح (تصحيح ورثته هذه الجلسة من عمل جلسة سابقة لم يُكمَل اختباره).

## 9. ملخص الحالة بعد B24

**◐ تقدّم حقيقي جوهري، ليست ☑.** الآلية الكاملة (كاتب أدلة + مرحلة worker + بروتوكول) حقيقية، مكتوبة، ومُختبَرة بقاعدة بيانات مُدرَجة يدوياً من جهة ومتصفح Chromium حقيقي من الجهة الأخرى — لكن النهاية-إلى-النهاية الكاملة (Chromium حقيقي + PostgreSQL حقيقي معاً في تشغيل واحد) لم تُنفَّذ فعلياً في أي بيئة تنفيذ هذه الجلسة وصلت إليها. فجوتان حقيقيتان جديدتان مُفصَح عنهما (لقطة كوكيز واحدة، `fp_key_hex` ثابت) تحدّان من اكتمال BEH-06 في الإنتاج الحقيقي اليوم، بصرف النظر عن سلامة الآلية نفسها.

**التوصية بالمرحلة التالية (تقييم هذه الجلسة، لم يُحسم تنفيذياً):** B22 (حالات الموافقة الكاملة، CON-04/CON-06) تبدو الآن الأنسب — جدولها الخاص في `doc/phases/R2-SCOPE.md` يذكر صراحة حاجتها لـ"BEH جزئياً لمصفوفة حدث×حالة الكاملة"، وB20/B24 معاً توفران الآن أساساً حقيقياً (تصنيف معرّفات + مستوى قوة حدث لكل حدث، مرتبطَين بـ`consent_state`) لا يعتمد على LLM فعّال ولا ترخيص بيانات خارجي (خلافاً لـB15/B18/B21). لم يُعَد فحص حالة مزوّدي LLM حيّاً في هذه الجلسة — B15 يُفترَض محجوباً كما كان حتى يُعاد فحصه صراحة.
