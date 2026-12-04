# تقرير المرحلة B28 — Scanner Runtime: تشغيل مسار الالتقاط الحقيقي عبر عمليات منفصلة

**التاريخ:** 2026-11-27. **الحالة: ◐ منجزة ومتحقَّقة فعلياً، ليست نداً مستقلاً من كتالوج Analysis 1 §2.3** — امتداد تشغيلي (runtime) يغلق الفجوة التي وصفتها B8/B19-B20/B24 صراحة: المنطق كان حقيقياً ومُختبَراً (claim/execute/complete، التقاط Chromium حقيقي محمي بـI8، كاتب أدلة، مرحلة `analyze_behavior`) لكن بلا أي عملية منفصلة تستهلكه فعلياً خارج عمليات pytest.

## 0. الطقوس والقراءة الفعلية قبل أي تعديل

قُرئت كاملة هذه الجلسة: `CLAUDE.md`، `doc/STATE.md` (278 سطراً، كامل)، `doc/phases/B7-report.md`، `B8-report.md`، `B19-B20-report.md`، `B24-report.md`؛ ثم بالكامل: `apps/api/tibyan/agent_api/{server,stage_hooks,nodes}.py`، `apps/scanner/tibyan_scanner/protocol/client.py`، `apps/scanner/tibyan_scanner/capture/{browser_session,bundle}.py`، `apps/scanner/tibyan_scanner/vantage.py`، `apps/api/tests/db/test_lab_pipeline_e2e.py`، `apps/api/tests/db/test_b24_browser_capture_pipeline_e2e.py`؛ كذلك `apps/api/tibyan/worker/{dag,pipeline,runner,orchestrator,stages,manifest}.py`، `apps/api/tibyan/public_api/{routes_audits,schemas}.py` (قراءة فقط — ملف غير مودع، لا تعديل)، `apps/scanner/tibyan_scanner/{authorization,fetch_gate,redaction,ssrf}.py`، `packages/tibyan_common/signing.py`، `apps/api/migrations/sql/0003_evid.sql`/`0005_ops.sql`، `packages/schemas/src/schema/{manifest,capture-bundle}.schema.json`، `packages/schemas/src/schema/taxonomy/limitation-codes.schema.json`، والملفات الموجودة فعلياً غير المودعة من جلسة سابقة (`apps/api/tibyan/__main__.py`، `apps/api/tibyan/worker/__main__.py`، `apps/api/tibyan/public_api/entrypoint.py`، `scripts/{start-local,stop-local,verify-local}.sh`، `LOCAL_RUN.md`) — هذه كانت القالب الذي بُنيت عليه نقاط الدخول الجديدة.

### خط الأساس (git status) قبل أي تعديل

```
M  .env.example
M  .gitignore
M  apps/api/tibyan/public_api/routes_audits.py
M  apps/extension/manifest.json
M  apps/web/src/App.tsx
M  apps/web/src/i18n/strings.ts
M  apps/web/src/pages/StatusPage.tsx
M  apps/web/src/router.tsx
M  apps/web/src/styles.css
M  apps/web/vite.config.ts
M  doc/OPEN_QUESTIONS.md
M  doc/STATE.md
M  docker-compose.yml
?? .claude/
?? AGENTS.md
?? "Claude outputs/"
?? LOCAL_RUN.md
?? apps/api/tibyan/__main__.py
?? apps/api/tibyan/public_api/entrypoint.py
?? apps/api/tibyan/worker/__main__.py
?? apps/web/src/components/AppShell.tsx
?? apps/web/src/pages/AboutPage.tsx
?? apps/web/src/pages/MethodologyPage.tsx
?? doc/phases/WEB-UI-REDESIGN-PLAN.md
?? scripts/
?? tibyan.tsx
```

**ملاحظة مهمة على نص المهمة:** نص المهمة الأصلي ذكر `stages.py`/`pipeline.py` كملفَين من ضمن التعديلات غير المودَعة — لم يظهر أي منهما مُعدَّلاً في `git status --short` الفعلي لهذه الجلسة (ربما وُصفا من حالة سابقة للمستودع). التزمتُ بالقاعدة نفسها بصرف النظر: لم ألمس `routes_audits.py`/`docker-compose.yml`/`vite.config.ts`/أياً من الملفات المذكورة أعلاه كتعديل. **الملفات غير المودَعة التي اضطُرِرت لتعديلها لأنها صميم نطاق هذه المهمة (البند 4):** `scripts/start-local.sh`، `scripts/stop-local.sh`، `scripts/verify-local.sh`، `LOCAL_RUN.md` — كانت جميعها موجودة بالفعل (غير مودَعة من جلسة سابقة لم تُكمَل/تُودَع) وتطابق تماماً ما يطلبه البند 4 حرفياً ("أضف تشغيل agent_api وتسجيل العقدة وحلقة الماسح")، فامتددتها بدل إعادة كتابتها. لم أمسّ أي ملف آخر من القائمتين أعلاه.

### الأرقام الفعلية قبل أي تعديل (baseline)

شُغِّلت كاملة مرتين: مرة ضد الحاوية الدائمة (منفذ 5433) ومرة ضد Testcontainers طازجة بالكامل (`TIBYAN_TEST_DATABASE_URL` غير معرَّف) — الثانية هي خط الأساس المعتمَد (الأولى حملت صفَّين فاشلَين زائفَين بسبب حالة متراكمة في الحاوية الدائمة من جلسات سابقة، لم يتكررا في Testcontainers الطازجة):

```
PYTHONUTF8=1 uv run pytest -q -m "not live_llm"
```

**النتيجة (Testcontainers طازجة، PostgreSQL 16 حقيقي):**
```
5 failed, 3978 passed, 4 deselected, 1 warning, 13 errors in 165.52s
```

**الفشل الخمسة (موجود مسبقاً، سببه تعديل غير مودَع في `routes_audits.py` لا علاقة له بـB28، ذُكر صراحة في `doc/STATE.md`'s سطر "تحديث تشغيل 2026-11-25" نفسه):**
```
FAILED apps/api/tests/db/test_public_api_http.py::test_unauthorized_target_is_403_target_blocked
FAILED apps/api/tests/db/test_public_api_http.py::test_target_blocked_route_registers_authorized_domain_then_succeeds
FAILED apps/api/tests/db/test_public_api_http.py::test_idempotency_key_replay_returns_same_audit
FAILED apps/api/tests/db/test_public_api_http.py::test_recent_audit_exists_409
FAILED apps/api/tests/db/test_public_api_lens.py::test_create_audit_accepts_source_lens
```
كل الخمسة يفشلون لنفس السبب: `create_audit`'s فحص مبكر جديد (غير مودَع) يرفض كل طلب `mode=live` بـ`422 validation_failed` قبل الوصول لفحص `core.authorized_domains`/409/idempotency — الاختبارات الخمسة كُتبت لمسار `live` القديم وتتوقع 403/202/409. **لم أُصلح هذا** (الملف خارج نطاقي صراحة، ولم أُعدّل هذه الاختبارات).

**13 عطل بيئي سابق الوجود، غير مرتبط (موثَّق من B7/B21/B24، `PermissionError [WinError 5]` حقيقي على `%TEMP%\pytest-of-<user>` على ويندوز):**
```
ERROR apps/api/tests/test_adapters_llm_doubles.py::test_replay_provider_* (×4)
ERROR lab/tests/test_generator.py::test_generate_site_writes_real_files_with_literal_quotes[*] (×9)
```

`ruff check .`/`mypy`/`PYTHONUTF8=1 uv run lint-imports` كانت نظيفة قبل أي تعديل (تحقَّقتُ منها بعد انتهاء عملي أيضاً، أدناه — صفر تغيير في هذه النتيجة).

## 1) agent_api — نقطة دخول حقيقية (`apps/api/tibyan/agent_api/__main__.py`)

`python -m tibyan.agent_api`: تقرأ `DATABASE_URL` (تفشل بخطأ واضح إن غابت)، `TIBYAN_AGENT_API_HOST`/`TIBYAN_AGENT_API_PORT` (افتراضي `127.0.0.1:8100`)، بلا `--reload` (هذا `ThreadingHTTPServer` خام، ليس تطبيق ASGI)، تستعمل `make_agent_api_server` القائمة بلا أي تعديل عليها، وتسجّل سطراً واحداً فقط (المضيف/المنفذ) — لا `DATABASE_URL` ولا أي ترويسة/جسم طلب يُطبَع مطلقاً (I7).

## 2) أداة تسجيل عقدة الماسح (`tools/register_scan_node.py`) + الوحدة المشتركة (`packages/tibyan-common/tibyan_common/node_identity_file.py`)

- **`node_identity_file.ensure_node_identity_file(key_file)`** (جديدة، في `tibyan_common` — الطبقة الوحيدة التي يُسمَح لكل من `apps/api`/`apps/scanner` باستيرادها معاً، نفس نمط نقل `signing.py`/`lab_mode.py` في B7/B8): يحمّل مفتاح Ed25519 خاص موجود (32 بايت خام، بلا PEM) أو يولّد مفتاحاً جديداً ويحفظه بصلاحيات مقيَّدة (`chmod 0o600` قدر الإمكان — أفضل مجهود على ويندوز، مُختبَر حقيقياً على POSIX في CI عبر اختبار يتخطّى نفسه على ويندوز). `key_id` يُشتَق حتمياً من المفتاح العام نفسه (`public_key_bytes.hex()`) لا يُخزَّن منفصلاً — فالملف وحده كافٍ لإعادة بناء الهوية الكاملة. **لا يُطبع ولا يُسجَّل المفتاح الخاص في أي مسار من هذه الوحدة.**
- **`tools/register_scan_node.py`**: يحمّل/يولّد الهوية عبر الوحدة أعلاه، ثم يستدعي `tibyan.agent_api.nodes.register_node` القائمة بلا تعديل (`ON CONFLICT (name) DO UPDATE` — idempotent بنيوياً: نفس الاسم + نفس ملف المفتاح = نفس صف `ops.nodes` في كل مرة). يسجّل `pool='sa'` و`capabilities={"vantage_verified": false, "lab_mode": ..., "local_dev": true}` (مفاتيح حرة الشكل — `ops.nodes.capabilities jsonb` بلا قاموس مغلق، تعليق DDL نفسه يعطي مثالاً `{lab_mode:false, chromium:"…", agent:"…"}`، فلا اختراع قاموس جديد). الافتراضي: `TIBYAN_NODE_KEY_FILE=.local-run/scanner-node.key` (ضمن `.gitignore` عبر `.local-run/` الموجود أصلاً).

### الموضع (vantage) — القرار والحدود

بحثتُ (لم أخترع) عن حقل مناسب لتسجيل "لا تحقق موضع حقيقي" في المخرجات المُصدَّرة: `core.manifests.manifest.vantage` (`ManifestVantage`) مخطط مولَّد بـ`additionalProperties:false` وحقول `country`/`asn`/`is_datacenter` فقط — لا حقل "verified". `core.verdicts.limitations` يملك كوداً مغلقاً مناسباً دلالياً (`vantage_dependent`، موجود في `packages/schemas/src/schema/taxonomy/limitation-codes.schema.json` منذ B2/B3) و`tibyan.domain.limitations.ManifestFacts.vantage_dependent` بالفعل حقل جاهز — لكن وصله الفعلي يحتاج تعديل `tibyan.worker.stages`'s استدعاءات `ManifestFacts()` الثابتة، وهذا **تعديل Worker صريح خارج النطاق المُعلَن للمهمة** ("لا إصلاح Worker"). قرَّرت عدم تجاوز هذا الحد: التسجيل الصريح في `ops.nodes.capabilities.vantage_verified=false` (قابل للاستعلام فعلياً بقاعدة بيانات حقيقية) هو ما بُني، والفجوة (عدم وصلها لـ`limitations`/`manifest`) مُسجَّلة بصدق في `doc/ASSUMPTIONS.md#A55` بدل تركها صامتة. **هذا ليس "fallback صامت من عقدة sa"** الممنوع في CLAUDE.md: `tibyan_scanner.vantage.verify_vantage` غير مُستدعاة إطلاقاً من أي مسار التقاط حقيقي اليوم (فجوة سابقة موثَّقة منذ B7/B19-B20)، فلا تراجع يحدث أصلاً ليُخفى — العلم الجديد يجعل غياب التحقق مرئياً، لا أكثر.

## 3) حلقة الماسح (`apps/scanner/tibyan_scanner/__main__.py`)

`python -m tibyan_scanner`: يحمّل الهوية من `TIBYAN_NODE_KEY_FILE` (يفشل بخطأ واضح إن لم تُسجَّل عقدة أولاً)، يبني `AgentV1Client` ضد `TIBYAN_AGENT_API_HOST`/`PORT` (نفس افتراضي `agent_api`)، ثم حلقة: `claim_job(queue="capture", pools=("sa",))` ← نبض قلب خلفي (`/jobs/{id}/heartbeat` كل 15 ثانية عبر خيط منفصل، يتوقف دوماً في `finally`) ← تنفيذ حسب `stage`:

- **`fetch_policy`**: `guarded_fetch` الحقيقية (I8 كاملاً — تفويض ثم SSRF ثم اتصال مثبَّت، بلا تكرار منطقها) ثم `{"text_original": <UTF-8 decode>, "http_status": ...}` — **خام عمداً، بلا أي تحويل HTML→نص** (استخراج نص حقيقي مؤجَّل لـP2 صراحة، كما طلبت المهمة).
- **`run_sessions`**: يُحلَّل `consent_state` من استعلام الرابط (`before`/`after_reject`، نفس نمط الاختبارات القائمة) ← `FpKeyScope(bytes.fromhex(job.fp_key_hex))` (مفتاح حقيقي لكل مهمة من `/jobs/claim`، لا ثابتاً) ← `run_browser_session` الحقيقية (Chromium خلف `EgressGuardProxy`) ← `build_capture_bundle` (`capture_kind="browser_v1"`) ← `complete_job`.
- **بلا أي اتصال بقاعدة بيانات** (لا استيراد `tibyan` إطلاقاً — مُثبَت بنيوياً بعقد `lint-imports`، لا اتفاقياً فقط).
- **فشل بكود مغلق دائماً، لا ابتلاع صامت**: أي استثناء يُصنَّف إلى أحد أكواد `protocol.models.FAIL_CODES` المغلقة (`dns_failure`/`target_forbidden`/`nav_timeout`/`connection_reset`/`agent_error`) عبر `_map_exception_to_fail_code` (تصنيف جديد، لا بوابة جديدة) ثم `fail_job`.
- **إيقاف نظيف**: `SIGINT`/`SIGTERM` يضبطان علماً يُفحَص بين المهام (المهمة الحالية تُكمَل/تفشل أولاً، لا إيقاف قسري في المنتصف)؛ التشغيل الفعلي (السكربتات) يستعمل `taskkill /T /F` على ويندوز (نفس الآلية التي تستعملها `stop-local.sh` أصلاً لعمليتي API/Worker — موثَّقة هناك بالفعل أن `kill` العادي لا يكفي على ويندوز).
- **تفويض الهدف (I8)**: يُمرَّر من استجابة `/jobs/claim` (`job.authorization`) ويُبنى منه `TargetAuthorization` فقط — لا منطق تفويض/SSRF جديد في هذه الوحدة إطلاقاً (كل استدعاء يمر عبر `guarded_fetch`/`run_browser_session` القائمتين بلا تعديل).
- **لا موقع (vantage) مُزيَّف**: لا استدعاء لـ`tibyan_scanner.vantage` هنا (لم يكن مُستدعًى من قبل، ولم أُضِفه — خارج هذا البند تحديداً كما نوقش أعلاه).

## 4) السكربتات (`scripts/start-local.sh`/`stop-local.sh`/`verify-local.sh`) و`LOCAL_RUN.md`

أُضيفت ثلاث خطوات حقيقية لـ`start-local.sh` بعد API/Worker/web: (7) `python -m tibyan.agent_api` خلفية، (8) `tools/register_scan_node.py` (يُشغَّل وينتظر، idempotent)، (9) `python -m tibyan_scanner` خلفية. `stop_stale`/`stop-local.sh` تُوقفان `agent_api.pid`/`scanner.pid` أيضاً بنفس آلية `taskkill` الموجودة. `verify-local.sh` أُضيفت له ثلاثة فحوص حقيقية جديدة (لم تُضعَّف الخمسة القديمة): (e) `agent_api` يرفض طلباً بلا توقيع بـ401 حقيقي، (f) عقدة ماسح واحدة مسجَّلة على الأقل في `ops.nodes`، (g) حلقة الماسح بدأت فعلياً (سطر `key_id=` الحقيقي في سجلها). `LOCAL_RUN.md` وُسِّع بقسم "مسار الالتقاط الحقيقي (B28)" يشرح الخطوات الثلاث ونقاط الوصول الجديدة.

## 5) اختبارات القبول — نتائج فعلية

كل الاختبارات أدناه شُغِّلت فعلياً (`PYTHONUTF8=1 uv run pytest -q apps/api/tests/db/test_b28_process_e2e.py -s`، PostgreSQL حقيقي على المنفذ 5433، Chromium حقيقي). ملف الاختبار: `apps/api/tests/db/test_b28_process_e2e.py` (جديد، process-level E2E — أربع عمليات OS حقيقية مستقلة عبر `subprocess.Popen` + `python -m tibyan`/`tibyan.worker`/`tibyan.agent_api`/`tibyan_scanner`، زائداً `tools/register_scan_node.py` كعملية قصيرة الأجل منفصلة وخادم HTTP محلي صغير يمثّل موقع `*.lab` المستهدَف فقط — لا استدعاء دالة داخل العملية لأي من الأربعة الرسمية).

```
3 passed in 39.58s   (A + B + C معاً في وحدة اختبار واحدة، process_stack بنطاق module)
```

### A) اختبار عملية-إلى-عملية — ✅ نجح فعلياً
`test_a_full_process_e2e_s1_honors_reject_reaches_consistent`: `POST /api/v1/audits` (حقيقي عبر `httpx`، المنفذ الفعلي لعملية API منفصلة) بـ`mode=lab`/سيناريو `s1_honors_reject` ← استطلاع `GET /api/v1/audits/{id}` حتى حالة نهائية (`completed`/`completed_with_limitations`) ← تحقَّق مباشرة من قاعدة البيانات:
- **4 جلسات حقيقية في `evid.sessions`** (`baseline#1/#2`, `reject#1/#2`).
- **ملاحظة صادقة على نص المهمة:** `capture_kind` (`browser_v1`) حقل على مستوى السلك في حزمة `/jobs/{id}/complete` فقط (`packages/schemas/src/schema/capture-bundle.schema.json`) — **لا يوجد عمود بهذا الاسم في `evid.sessions`** (تحقَّقتُ بقراءة `0003_evid.sql` مباشرة، لا افتراضاً). الدليل الحقيقي البديل المُتحقَّق بدلاً منه: `evid.value_observations` (>0 صف — لا يكتبها إلا `insert_browser_capture`، أبداً المسار الرفيع القديم) و`evid.events` (>0 صف) و`core.identifier_findings`/`core.event_analysis` (التحقَّق منهما إضافياً خارج نص الاختبار نفسه، أدناه).
- `evid.seal_evidence()`/`evid.verify_chain()` قَبِلا السلسلة الحقيقية (`ok=True`).
- **حكم `core.verdicts` حقيقي: `("consistent", "insufficient")`** — مطابق تماماً لحقيقة سيناريو `s1_honors_reject` المرجعية (الموقع لا يتصل بـ`ads.lab` إطلاقاً قبل أو بعد الرفض).
- **اكتشاف حقيقي أثناء التحقق (مُفصَح عنه، لا يحجب القبول — النتيجة صحيحة رغم ذلك):** كل جلسة من الأربع تنتج حدثاً حقيقياً واحداً على الأقل (طلب التنقّل الأساسي نفسه لصفحة الموقع، طرف أول). `tibyan.worker.stages.run_analyze_behavior` يكتب صفاً في `core.event_analysis` لـ**كل** حدث بصرف النظر عن `party_relation` (لا يستثني الطرف الأول) — و`_phenomena_for_audit`'s الفرع "حقيقي" (حين توجد صفوف `core.event_analysis`) يضبط `matches_recipient=True` بمجرد وجود أي صف محلَّل، بلا تمييز بحسب الجهة المستهدَفة فعلياً. هذا **لا يكسر النتيجة هنا** لأن `classify_event_strength` يحسب `evidence_level=1` بصدق لحدث طرف أول بلا أي معرّف (`documented_entity_no_qualifying_identifier`)، وبوابة `evaluate_predicate` تتطلب `evidence_level>=2` (required_level للمحمول) لتعتبر الظاهرة "مرصودة فعلاً" — فتُهمَل صفوف الطرف الأول الضعيفة الدليل تلقائياً عبر عتبة القوة لا عبر `matches_recipient` نفسها. **هذا تحقَّق تجريبياً بالاستعلام المباشر عن `evid.events`/`core.event_analysis` لمراجعة حقيقية من هذا التشغيل، لا نظرياً فقط.** سُجِّل كملاحظة دقّة إضافية لـ`_phenomena_for_audit` في `doc/LEARNINGS.md#80` و`doc/DECISIONS.md#D-ENG-B28-1`'s سياق (لا في `doc/OPEN_QUESTIONS.md` — ذلك الملف من ضمن التعديلات غير المودَعة قبل هذه الجلسة، لم أُعدِّله حفاظاً على عزل عملي عنه، §8 أدناه) — ليست عطلاً يحتاج إصلاحاً فورياً، وخارج نطاق B28 ("لا إصلاح Worker").

### B) فشل صادق — ✅ نجح فعلياً
`test_b_unreachable_lab_target_fails_honestly`: عملية ماسح منفصلة (بنفس العقدة المسجَّلة) موجَّهة نحو منفذ محلي مغلَق فعلياً (رُبط ثم أُغلق فوراً — `ConnectionRefusedError` حقيقي مضمون). `fetch_policy` (مرحلة `HARD_FAILURE_STAGES`) تفشل بكود مغلق حقيقي (`connection_reset`، عبر `_map_exception_to_fail_code`) ← `core.audit_stages` يسجّل `status='failed'` مع `error.code` حقيقي غير فارغ ← التدقيق يصل لحالة نهائية (`failed`) — **بلا أي تجمّد**، خلال أقل من دقيقتين (المهلة المضبوطة 120 ثانية، النتيجة الفعلية أسرع بكثير لأن `fetch_policy` فاشل القناة الصلبة يُطلِق `finalize` فوراً دون انتظار بقية جلسات `run_sessions`).

### C) أمني — ✅ نجح فعلياً (جزآن)
`test_c_unregistered_signing_key_is_rejected_with_401`: مفتاح Ed25519 جديد (`generate_node_identity`، لم يُسجَّل في `ops.nodes` إطلاقاً) يوقّع طلب `heartbeat` حقيقي ضد عملية `agent_api` الفعلية الجارية ← **401 حقيقي** (`AgentProtocolError.status == 401`) — لا خادم اختبار، بل العملية الحقيقية نفسها.

**لا قيمة كوكيز خام في سجلات العمليات الأربع:** زُرعت قيمة canary معروفة (`b28-i7-canary-4f9a3c2e8b1d7f6a0c5e9b2d4f8a1c3e`، سلسلة اصطناعية شبيهة الشكل فقط — ليست سراً حقيقياً) كـ`Set-Cookie` حقيقي من موقع المختبر في اختبار A، ثم فُحصت كل ملفات سجلّ stdout/stderr للعمليات الأربع (`api.log`/`worker.log`/`agent_api.log`/`scanner-a.log`) حرفياً بحثاً عنها — **صفر تطابق** (مُضمَّن كـ`assert` فعلي داخل `test_a_...`، لا خطوة منفصلة فقط).

## 6) الانحدار الكامل بعد التعديل

```
PYTHONUTF8=1 uv run pytest -q -m "not live_llm"
```
**النتيجة (Testcontainers طازجة):**
```
5 failed, 3986 passed, 4 deselected, 1 warning, 13 errors in 220.73s (0:03:40)
```

**المقارنة بخط الأساس:** نفس الخمسة فشلاً القديمة بالضبط (سببها تعديل `routes_audits.py` غير المودَع، خارج نطاقي)، نفس 13 عطلاً بيئياً (سابقة الوجود، غير مرتبطة)، و**3986 يمر = 3978 (خط الأساس) + 8 بالضبط** (5 في `test_node_identity_file.py` + 3 في `test_b28_process_e2e.py`، كلها اختبارات B28 الجديدة، كلها تمر) — مطابقة حسابية تامة، صفر انحدار حقيقي.

`uv run ruff check .`: نظيف. `uv run mypy`: نظيف (146 ملفاً مصدرياً). `PYTHONUTF8=1 uv run lint-imports`: **7/7 عقود، 0 مكسور** (`scanner-never-imports-api`/`api-never-imports-scanner` ضمنها — حلقة الماسح الجديدة لا تستورد `tibyan` إطلاقاً، مُثبَت بنيوياً). `tools/check_banned_phrases.py` على كل ملفات B28 الجديدة: نظيف (بعد تصحيح تطابقين زائفين — "defined"/"safe" يطابقان سلاسل فرعية ممنوعة نصياً، نفس درس B8 `doc/LEARNINGS.md#38` تكرر هنا).

## 7) ما لم يكتمل عمداً (مُفصَح عنه)

- **لا تحويل HTML→نص حقيقي لـ`fetch_policy`** — خام عمداً، P2 مؤجَّلة كما طلبت المهمة صراحة.
- **وصل `vantage_verified=false` بـ`core.verdicts.limitations`/`core.manifests.manifest`** لم يُبنَ — يحتاج تعديل `tibyan.worker.stages` (خارج النطاق، "لا إصلاح Worker")؛ مُسجَّل `doc/ASSUMPTIONS.md#A55`.
- **ملاحظة دقّة `_phenomena_for_audit`'s** (القسم 5-A أعلاه): `matches_recipient=True` لا يميّز الطرف الأول عن الثالث عند وجود صفوف `core.event_analysis` — غير معطِّلة اليوم (عتبة `evidence_level` تمتصّها)، لكنها فجوة دقّة حقيقية قد تظهر لاحقاً مع سيناريوهات أكثر تعقيداً. لم أُصلحها (خارج النطاق).
- **لا mTLS حقيقي لـ`agent_api`** — نفس الفجوة المُفصَح عنها منذ B8 (التوقيع التطبيقي Ed25519 هو الحد الأمني المُختبَر، لا طبقة النقل).
- **السيناريوهات الستة الأخرى من B6 لا تزال غير موصولة بعملية ماسح حقيقية منفصلة** — هذه الجلسة أثبتت `s1_honors_reject` فقط (المطلوب حرفياً في معيار القبول A).

## 8) ملفات غير مودَعة لمستُها (إلزامي بنص المهمة) + فجوة تبعية مُفصَح عنها

`scripts/start-local.sh`، `scripts/stop-local.sh`، `scripts/verify-local.sh`، `LOCAL_RUN.md` — كانت الأربعة موجودة بالفعل كملفات غير مودَعة (`??` في `git status`) من عمل جلسة سابقة لم تُودَع قط؛ امتددتها (لم أعِد كتابتها من الصفر) لأنها **بالضبط** ما يطلبه البند 4 من نطاق هذه المهمة، وأودعتها ضمن عملي (هي تسليم صريح لهذه المهمة، لا تعديلاً عرضياً على عمل غير متعلّق). لم أمسّ أي ملف آخر من قائمة التعديلات/الإضافات غير المودَعة الأخرى ولم أُودِعها (`routes_audits.py`، `docker-compose.yml`، `vite.config.ts`، `.env.example`، `.gitignore`، ملفات `apps/web/*`، `apps/extension/manifest.json`، `AGENTS.md`، `.claude/`، `tibyan.tsx`، `doc/OPEN_QUESTIONS.md`، `doc/phases/WEB-UI-REDESIGN-PLAN.md`).

**فجوة تبعية حقيقية مُفصَح عنها عمداً:** `scripts/start-local.sh` (حتى قبل تعديلاتي) يستدعي `python -m tibyan`/`python -m tibyan.worker`، المُعرَّفتين في `apps/api/tibyan/__main__.py`/`apps/api/tibyan/worker/__main__.py`/`apps/api/tibyan/public_api/entrypoint.py` — هذه الثلاثة أيضاً موجودة بالفعل غير مودَعة من نفس الجلسة السابقة، لكنها **ليست** من نطاق مهمة B28 الصريح (لا الأدلة الأربعة المطلوبة ولا البنود 1-4)، ولم أكتبها ولم أُعدِّلها. طبّقتُ القاعدة حرفياً: لم أُودِعها معي. **النتيجة العملية:** السكربت الذي أودعته يعتمد على ملفات ليست (بعد) في تاريخ Git — فجوة كانت موجودة بالضبط بنفس الشكل قبل جلستي (السكربت القديم غير المودَع كان يستدعي نفس الوحدات غير المودَعة أصلاً)، لم أُحدِثها ولم أُفاقمها، فقط امتددتها بخطواتي الثلاث الجديدة (agent_api/تسجيل العقدة/الماسح) التي *هي* مودَعة بالكامل ضمن هذا الالتزام. إن أراد المالك قصة تشغيل محلي مودَعة بالكامل ذاتياً، فإيداع الثلاثة ملفات تلك قرار منفصل يخصّه، لا قرار اتخذته أنا من تلقاء نفسي خارج نطاق مهمتي.

## 9) الملفات الجديدة التي أودعتها

- `apps/api/tibyan/agent_api/__main__.py`
- `tools/register_scan_node.py`
- `packages/tibyan-common/tibyan_common/node_identity_file.py`
- `packages/tibyan-common/tests/test_node_identity_file.py`
- `apps/scanner/tibyan_scanner/__main__.py`
- `apps/api/tests/db/test_b28_process_e2e.py`
- `doc/phases/B28-report.md` (هذا الملف)
- تحديثات: `doc/ASSUMPTIONS.md` (A55)، `doc/STATE.md`، `doc/PLAN.md`، `doc/LEARNINGS.md`، `doc/DECISIONS.md`
- تمديدات على ملفات غير مودَعة موجودة مسبقاً (القسم 8): `scripts/start-local.sh`/`stop-local.sh`/`verify-local.sh`، `LOCAL_RUN.md`
