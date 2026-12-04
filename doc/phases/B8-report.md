# تقرير المرحلة B8 — الطابور وخط الأنابيب والمحركات الأساسية

## 0. القراءة الفعلية قبل البناء

قُرئت هذه الجلسة (لا اعتماداً على ملخصات سابقة): `CLAUDE.md`، `doc/STATE.md`، `doc/PLAN.md#B8`، `doc/DECISIONS.md` كاملاً (103 سطراً، صفحتان)، `doc/OPEN_QUESTIONS.md`، `doc/ASSUMPTIONS.md`، `doc/LEARNINGS.md`، `Analysis/Detailed Analysis 3.txt §4.3` (رسم الـDAG)، `§4.4.6-4.4.8` (بروتوكول `/agent/v1`)، `§4.5.7-4.5.9` (أدوار الصلاحيات واختبارات المخطط)، `§4.6` (الطابور كاملاً، الاستعلام الأساسي والقواعد)، `apps/scanner/tibyan_scanner/protocol/{models,signing,client}.py` وخادم B7 المرجعي للاختبار (`apps/scanner/tests/_agent_v1_test_server.py`، تأكَّد أنه **ليس** قابلاً للترقية — بلا قاعدة بيانات إطلاقاً، قاموس عملية فقط)، `apps/api/migrations/sql/*.sql` كاملة (`ops.jobs`/`ops.nodes`/`core.audits`/`core.audit_stages`/دوال `evid.append_ledger`/`seal_evidence`/`verify_chain`)، `apps/api/tibyan/domain/{gates,predicates,verifiability,limitations}.py`، و`lab/tibyan_lab/scenarios/s1_honors_reject.py` + `generator.py` + B7's `test_lab_integration.py` (النمط المُعاد استخدامه هنا، ممتداً عبر الطابور/agent_api الحقيقيين بدل استدعاء مباشر داخل العملية).

## 1. عطل بيئة تنفيذ سابق لم يتكرر: Docker يعمل فعلياً هذه المرة

`docker info` نجح فوراً (خلافاً لثلاث جلسات سابقة: B1 فشل تماماً، B3 تذبذب، B4 اعتمد بديلاً). `docker compose up -d postgres` بنى وشغَّل الحاوية (منفذ 5433، نفس تهيئة B1/B3) دون أي تدخل. طُبِّقت الهجرات 0001-0007 الحقيقية (`alembic upgrade head`) عليها بنجاح فوري. كل اختبارات هذه المرحلة **تحقَّقت مرتين فعليتين مستقلتين**:
1. ضد هذا المثيل الدائم (`TIBYAN_TEST_DATABASE_URL`) للتكرار السريع أثناء البناء.
2. ضد Testcontainers فعلية جديدة بالكامل من الصفر (المسار القياسي الذي ستستعمله CI) — **82/82 اختباراً في `apps/api/tests/db/` يمر بنفس النتيجة بالضبط** (`unset TIBYAN_TEST_DATABASE_URL`، تشغيلة منفصلة، 23.80 ثانية شاملة بدء/إيقاف الحاوية والهجرات).

## 2. ما بُني فعلياً

### 2.1 الطابور (`tibyan.ports.queue` + `tibyan.adapters.queue.postgres_queue`)
`Queue` (Protocol): `enqueue`/`claim`/`heartbeat`/`complete`/`fail`. `PostgresQueue`: تنفيذ حرفي لاستعلام §4.6 (`FOR UPDATE SKIP LOCKED` CTE داخل `UPDATE` ذري واحد)، fencing حقيقي (`WHERE locked_by=$2`) على `heartbeat`/`complete`/`fail`، `reap_expired_leases`، و`listen`/`wait_for_notification` عبر `LISTEN`/`psycopg.Connection.notifies()` الحقيقي (لا استطلاع متنكِّر — الاستطلاع الاحتياطي كل 5 ثوانٍ الذي يذكره §4.6 متروك لحلقة عامل مستقبلية، لا لهذه الدالة).

### 2.2 DAG وخط الأنابيب (`tibyan.worker.dag`/`pipeline`/`stages`/`runner`/`orchestrator`)
12 عقدة مطابقة لرسم §4.3 (بتبسيط مُفصَح عنه، §5 أدناه). `on_stage_complete` يفحص اكتمال تبعيات كل عقدة لاحقة وُيدرجها عبر `idempotency_key` فريد — نفس قيد `UNIQUE` الذي يجعل الطابور نفسه idempotent يجعل الانضمام ذرياً بنيوياً. `apply_stage_once` (حرفياً `idempotency_key = audit_id:stage`، كما سمّتها المهمة) يمنع تكرار أي أثر جانبي لمرحلة. `finalize_audit` يحسم `completed`/`completed_with_limitations`/`failed` من `core.audit_stages` الحقيقية وفق قاعدة §4.3 الحرفية.

### 2.3 `agent_api` الحقيقي (`tibyan.agent_api.{server,nodes,stage_hooks}`)
أول خادم إنتاجي حقيقي لـ`/agent/v1` — `ThreadingHTTPServer` + تحقق Ed25519 ضد `ops.nodes.public_key` **من قاعدة بيانات حقيقية** (لا قاموس عملية كخادم B7 المرجعي، الذي تأكَّد أنه غير قابل للترقية مباشرة لهذا السبب بالذات). سبعة مسارات §4.4.7 كاملة. `stage_hooks.py` يربط اكتمال/فشل مهمة `agent_api` بإدخال `evid.*` الحقيقي (`tibyan.adapters.db.evidence_ingest`) وبآلية الانضمام في `pipeline.py`.

### 2.4 نقل Ed25519 إلى `packages/tibyan_common/signing.py`
`agent_api` يحتاج **تحقق** نفس التوقيع الذي بناه B7 **لتوليده** في `tibyan_scanner`، لكن عقدي `.importlinter` (`api-never-imports-scanner`/`scanner-never-imports-api`) يمنعان الاستيراد في أي اتجاه. نُقل المصدر الوحيد للحقيقة إلى `tibyan_common` (نفس نمط نقل Lab Mode في B7، `D-ENG-B7-1`). `apps/scanner/tibyan_scanner/protocol/signing.py` يعيد التصدير فقط. **12 اختباراً قديماً في `apps/scanner/tests/test_protocol_{signing,client}.py` تمر دون أي تعديل في محتواها.**

### 2.5 `public_api` الحدّي (`tibyan.public_api.server`)
نقطتان فقط (`POST /api/v1/audits` لإنشاء مراجعة مختبر، `GET /api/v1/audits/{id}` للحالة) — **ليس سطح B9**، كما طلبت المهمة صراحة.

## 3. نتائج التحقق الفعلية (مطلوبة في المهمة بالتحديد)

### 3.1 سباق المطالبة المتزامنة — إثبات حصري فعلي
`apps/api/tests/db/test_queue_concurrency.py` (5 اختبارات، كلها ضد PostgreSQL حقيقي):
- **مطالبتان متزامنتان لصف واحد (`threading.Barrier`):** `len(claimed) == 1` بالضبط — الخاسر يرى `None` (لا خطأ، لا تأخيراً، `SELECT ... FOR UPDATE SKIP LOCKED` ببساطة لا يرى الصف المقفول).
- **8 عمال/200 مهمة (`ThreadPoolExecutor`):** `len(claimed_ids) == 200` بالضبط و`len(set(claimed_ids)) == 200` — صفر ازدواج عبر كل العمال.
- **Fencing:** إنهاء من عامل فُقد عقده (`locked_by` تغيَّر يدوياً لمحاكاة إعادة الإسناد) يُرفض (`complete()` يُعيد `False`)؛ العامل الصحيح ينجح.
- **استيقاظ `NOTIFY` الحقيقي:** `wait_for_notification(timeout=10)` من خيط منفصل، `NOTIFY` حقيقي يُطلَق من `INSERT INTO ops.jobs` (المُشغِّل المبني في B3) بعد 0.5 ثانية — الاستيقاظ الفعلي استغرق **أقل من 3 ثوانٍ** من مهلة 10.
- **الدليل الزمني المعاكس (إثبات أنه ليس استطلاعاً متنكِّراً):** بلا أي `NOTIFY`، `wait_for_notification(timeout=1.5)` استغرق **≥1.4 ثانية فعلياً** قبل إرجاع `False` — حجب حقيقي للمهلة كاملة، لا إرجاع فوري.

### 3.2 Idempotency — إثبات عدم تكرار الأثر الجانبي
`apps/api/tests/db/test_pipeline_idempotency.py` (4 اختبارات):
- `apply_stage_once` باستدعاءين/ثلاثة متتالية بنفس `idempotency_key = audit_id:stage`: الأثر الجانبي (دالة `side_effect` تُلحق بقائمة) يُنفَّذ **مرة واحدة فقط** (`calls == [1]` لا `[1, 1, 1]`).
- معزول لكل مرحلة على حدة (مفتاحان مختلفان لنفس المراجعة يُطبَّقان كلاهما).
- انضمام فرعين متنافسين فعلياً (`extract_claims`/`seal_evidence` كلاهما يكتمل في خيطين متزامنين، كلاهما يحاول إنشاء `enrich_entities`): **صف واحد فقط** في `ops.jobs` لـ`enrich_entities`، وواحد فقط من الخيطين يرى نفسه "من أنشأه".

### 3.3 توجيه الفشل الجزئي — ثلاث حالات مميَّزة فعلياً
`apps/api/tests/db/test_pipeline_partial_failure.py` (5 اختبارات، كلها تكتب/تقرأ `core.audits`/`core.audit_stages` حقيقيين):
- كل المراحل `succeeded` → `completed`.
- `render_pdf` وحدها `degraded` (البقية `succeeded`) → `completed_with_limitations`.
- `validate_target` `failed` → `failed`.
- `fetch_policy` `failed` رغم أن فرع `run_sessions`/`seal_evidence` نجح بالكامل → `failed` (ليس "آخر مرحلة" فقط، بل قاعدة §4.3 الحرفية).
- اختبار واحد يُثبت الحالات الثلاث **متمايزة فعلياً عن بعضها** (`{"completed", "completed_with_limitations", "failed"}` كمجموعة، لا تداخل).

### 3.4 خادم `agent_api` الحقيقي — توقيع حقيقي فوق مقبس حقيقي
`apps/api/tests/db/test_agent_api_server.py` (6 اختبارات) — عميل B7 **الحقيقي** (`tibyan_scanner.protocol.client.AgentV1Client`)، لا خادم اختبار:
- `heartbeat`/دورة حياة مهمة كاملة (claim→heartbeat→upload→complete)/`fail`/`egress-echo` (يعيد عنوان `127.0.0.1` الحقيقي من المقبس الفعلي، لا قيمة ثابتة).
- **401:** مفتاح غير مسجَّل في `ops.nodes` → `AgentProtocolError.status == 401`.
- **409:** `X-Content-SHA256` لا يطابق الجسم الفعلي → `status == 409`.

### 3.5 التكامل الكامل من طرف لطرف — سيناريو `s1_honors_reject`
`apps/api/tests/db/test_lab_pipeline_e2e.py` (اختبار واحد شامل): طابور حقيقي → `agent_api` حقيقي → عميل B7 الحقيقي ينفّذ `guarded_fetch`/`run_session` (SSRF+تفويض حقيقيين) ضد خادم HTTP محلي يخدم صفحات `lab/tibyan_lab/generator.py` الحقيقية → إدخال `evid.documents`/`evid.sessions`/`evid.events` حقيقي (`row_hash` عبر `tibyan.adapters.db.canonical_hash`، فعلياً يُسلسل ضمن سلسلة `evid.append_ledger`) → `evid.seal_evidence()` الحقيقية (استدعاء SQL فعلي، لا محاكاة) → `tibyan.domain.predicates.evaluate_predicate`/`gates.decide_forward` **الحقيقيتان غير المعدَّلتين** → `INSERT INTO core.verdicts` حقيقي يجتاز كل قيود B3 (`consistent_gate` وغيرها) → **النتيجة: `verdict='consistent'`، مطابقة تماماً لحقيقة B6 المرجعية لهذا السيناريو** → `core.audits.status = 'completed_with_limitations'` (لأن `render_pdf` تُسجِّل `degraded` بصدق) → `evid.verify_chain()` يقبل السلسلة الحقيقية (`ok=True`).

## 4. الانحدار الكامل

`uv run pytest -q` (كامل المستودع، `-m "not live_llm"`): **2280 اختباراً يمر + 3 مُتخطّاة عمداً** (كانت 2259 بعد B7؛ +21 اختباراً جديداً: 5+4+5+6+1). محقَّق مرتين (Testcontainers جديدة بالكامل + مثيل compose دائم) بنفس النتيجة. `ruff check .`: نظيف (33 مخالفة أولية — أسطر طويلة وترتيب استيراد — أُصلحت كلها فعلياً، لا تجاهل). `mypy`: نظيف (4 أخطاء أولية — `Json` من وحدة فرعية، إرجاع `Any`، `str|None` إلى `str` — أُصلحت). `uv run lint-imports`: **7 عقود KEPT، 0 مكسور** (بما فيها `api-never-imports-scanner` رغم نقل التوقيع المشترك). `npx jscpd`: نظيف (صفر تكرار). `tools/check_db_banned_columns.py` ضد القاعدة الحقيقية: نظيف. `tools/check_banned_phrases.py` على كل ملفات B8 الجديدة: نظيف بعد تصحيحين (كلمتان إنجليزيتان عاديتان "defined"/"race-safe" طابقتا سلاسل فرعية ممنوعة "fine"/"safe" بمطابقة نصية حرفية لا بحدود كلمة — `doc/LEARNINGS.md#38`).

## 5. فحص الأسرار قبل أي إيداع

`grep` فعلي على كل ملفات B8 الجديدة بحثاً عن كلمات مرور التطوير المعروفة (`tibyan_*_dev_only_not_a_secret`) وتوقيعات مفاتيح `tools.txt.txt`: **صفر تطابق**. لا مفتاح Ed25519 حقيقي (كلها مُولَّدة بـ`generate_node_identity()` لكل اختبار، عشوائية، لا تُكتب لملف).

## 6. ما لم يُبنَ عمداً (مُفصَح عنه، `doc/OPEN_QUESTIONS.md#34-38`)

- **خدمة إدخال `evid.*` كاملة:** فقط `documents`/`sessions`/`events` (شكل طلب طرف ثالث واحد) — بالقدر الذي يحتاجه المسار الوحيد المُختبَر. `value_observations`/`input_actions`/`artifacts` (التخزين الثنائي الفعلي) لم تُبنَ.
- **لا mTLS حقيقي لـ`agent_api`:** الحدّ الأمني المُختبَر فعلياً توقيع Ed25519 التطبيقي، لا طبقة النقل.
- **لا تخزين ثنائي دائم للمرفقات (MinIO):** `X-Content-SHA256` يُتحقَّق منه ضد البايتات الحقيقية المرفوعة، لكنها لا تُحفَظ بعد الاستجابة.
- **`render_pdf` بلا أي تنفيذ حقيقي:** `apps/renderer` لا يزال سقالة B1؛ كل مراجعة حقيقية كاملة ستنتهي بـ`completed_with_limitations` لا `completed` حتى يُبنى فعلياً.
- **سلسلة `extract_claims`/`verify_quotes`/`detect_contradictions` الحقيقية بالنموذج غير مبنيّة:** B8 تستهلك نص ادعاء معروف من المختبر مسبقاً (غير مخترَع — من `LabClaim` الحقيقي)، وتتحقق منه بمطابقة سلسلة حرفية فعلية + مُشغِّل `verify_claim_quote` المستقل في قاعدة البيانات. هذا شريحة رفيعة مُفصَح عنها، مطابقة حرفياً لتعريف إنجاز B8 ("بلا كل العمق — فقط ما يلزم المسار الكامل").
- **سيناريو واحد فقط (`s1_honors_reject`) وُصِل عبر المسار الكامل من طرف لطرف.** الستة الأخرى من B6 لم تُوصَل بعد.
- **عمق محركات E1 (استخراج ادعاءات حقيقي بالنموذج) وE5 (تحليل جهات كامل) لم يُبنَ** — فقط الواجهة الدنيا التي يحتاجها هذا المسار.

## 7. التوصية لـB9

**B9 — API العام**، كما ينص `doc/PLAN.md` نفسه: REST كامل تحت `/api/v1` + SSE + RFC 9457 + OpenAPI مولَّد من Pydantic، يستبدل (لا يمتد) `tibyan.public_api.server` الحدّي الذي بناه B8. أولوية ثانية موازية مفيدة: خدمة إدخال `evid.*` أعمق لتوصيل بقية سيناريوهات B6، وبناء `apps/renderer` فعلياً (يحوّل `completed_with_limitations` إلى `completed` حقيقياً لأول مرة في المشروع).
