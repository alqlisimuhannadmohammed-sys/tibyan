# B12b-report.md — إغلاق الفجوات الست من B12 (جلسة متابعة، لا مرحلة جديدة في `doc/PLAN.md`)

**التاريخ:** 2026-11-20 (نفس يوم B12). **الحالة:** ◐ **4 من 6 فجوات مُغلَقة فعلياً، 1 مُغلَقة جزئياً بتقدّم حقيقي وعائق مختلف موثَّق، 1 لا تزال مفتوحة لسبب خارج السيطرة.** هذه جلسة متابعة بموافقة مالك صريحة لإصلاح الفجوات الست التي حدَّدها `doc/phases/B12-report.md` كمعطِّلة لوصف R1 بـ"الكاملة أخضر" — لا تُرقَّم كمرحلة جديدة في `doc/PLAN.md`.

## 0. منهجية

كل رقم هنا من تشغيل فعلي في هذه الجلسة: الحالة الحقيقية لكل بند أُعيد التحقق منها بقراءة الشيفرة مباشرة قبل أي إصلاح (لا الاعتماد على وصف B12 بثقة عمياء)، وكل إصلاح له اختبار حقيقي يُثبته ضد PostgreSQL حقيقي (Testcontainers) أو خدمة حقيقية.

## 1. الستة بالتفصيل

### #44 — عطل تجمّد `claim={}` — **مُصلَح**

**الجذر الحقيقي (أعمق مما وصفه B12):** `run_extract_claims` تقرأ `claim_spec["quote_text"]` بلا تحقق؛ مع `claim={}` ترفع `KeyError`. لكن `apply_stage_once` (`tibyan.worker.pipeline`) تُعلِّم مفتاح عزلها الخاص "مُطبَّق" (`UPDATE ops.jobs SET status='succeeded'`) **قبل** تشغيل الأثر الجانبي، والاتصال `autocommit=True` — فالالتزام فوري وغير قابل للتراجع. حين يرمي الأثر الجانبي استثناءً، تبقى العلامة "مُطبَّقة" للأبد بينما الأثر الجانبي الحقيقي لم يحدث، فلا إعادة محاولة لاحقة (حتى لو عولج السبب) تُعيد تشغيله. الاستثناء نفسه يصل فقط إلى `tibyan.worker.runner.run_one_pipeline_job`'s `except Exception` العام الذي يُفشل **مهمة الطابور** فقط (`QUEUE.fail(..., retry=False)`) — لا يلمس `core.audit_stages`/`ops.audit_progress` إطلاقاً، فلا حدث SSE، ولا صف فاشل.

**اكتشاف أعمق أثناء الإصلاح:** `on_stage_complete` لم يكن يُفعِّل `finalize` **إطلاقاً** عند فشل أي مرحلة حرجة (`HARD_FAILURE_STAGES = {validate_target, fetch_policy, run_sessions}`) — لا فقط حالة `claim={}`. بما أن `finalize_audit` (الكاتب الوحيد لـ`core.audits.status`) يُستدعى فقط من مرحلة `finalize`، وبما أن `finalize` لا تُفعَّل أبداً تلقائياً عند فشل حرج، **أي** فشل حرج حقيقي (ليس فقط `claim={}`) كان سيُجمِّد المراجعة للأبد على `queued`/`running` — عطل أعمق وأعمّ مما وصفه B12/`doc/OPEN_QUESTIONS.md#44` الأصلي.

**الإصلاح:**
1. `tibyan.worker.stages._missing_claim_fields` + `run_validate_target`: تحقق شامل لكل حقل يحتاجه `run_extract_claims` (`quote_text`/`predicate_id`/`polarity`/`modality`/`condition_type`/`actions`/`data_categories`) **قبل** أي عزل/تطبيق، في `validate_target` (أول مرحلة، عضو `HARD_FAILURE_STAGES` أصلاً) — يفشل سريعاً بخطأ `invalid_claim_spec` حقيقي بدل التجمّد العميق. اختيار `validate_target` بدل `extract_claims` نفسها مقصود (`D-ENG-B12b-1`): يطابق تصنيف Analysis 3 §4.3 (خطأ إدخال بنيوي = `failed`، لا نقص أدلة = `completed_with_limitations`) دون توسيع `HARD_FAILURE_STAGES` لتشمل `extract_claims` كلها (ما كان سيُحوِّل حالة `quote_not_found_in_document` الموجودة أصلاً خطأً من `completed_with_limitations` الصحيحة إلى `failed`).
2. `tibyan.worker.pipeline.on_stage_complete`: عند `status="failed"` لعضو `HARD_FAILURE_STAGES`، يُفعِّل `finalize` مباشرة (تجاوز فحص الاعتماديات العادي، لأن `render_pdf` الحقيقية لن تُشغَّل أبداً بعد فشل حرج).

**الاختبار:** `apps/api/tests/db/test_pipeline_claim_validation.py` (جديد، 3 اختبارات): إعادة إنتاج مباشرة عبر `drain_pipeline_queue` (تثبت عدم محاولة `fetch_policy`/`extract_claims` إطلاقاً، ووصول `finalize`)، وتدفّق HTTP/SSE حقيقي كامل (عميل `httpx` يستهلك `GET /audits/{id}/stream` حتى حدث نهائي حقيقي، لا مهلة 60 ثانية كما كان سيحدث قبل الإصلاح).

### #42/#52 — رابط `/report` معلَّق (404) — **مُصلَح بالخيار (أ) المصغَّر**

`GET /audits/{id}/report` حقيقية جديدة (`routes_audits.py::get_report` + `schemas.py::ReportOut`): تقرأ أحدث صف `core.reports` الحقيقي + ملخّصات `core.verdicts` الحقيقية لنفس المراجعة (إعادة استعمال نفس منطق `list_verdicts`، لا تكرار) — **ليست** `gate_checklist[]`/`sentence_ar`/`caveats[]` الكاملة التي تصفها C17 (خارج النطاق عمداً، تحتاج محرّك تأليف جمل حكم كامل غير موجود). 404 صادق لمراجعة لم تصل `build_report` بعد (لا تقرير فارغ مزيَّف).

**الاختبار:** `test_public_api_e2e.py` (200 لمراجعة كاملة وصلت `completed`)، `test_pipeline_claim_validation.py` (404 لمراجعة فشلت في `validate_target`، لم تصل `build_report` إطلاقاً).

### #36 — `render_pdf` معطَّل دائماً — **مُصلَح بمُصيِّر أدنى حقيقي**

`apps/renderer/tibyan_renderer/render.py` (جديد): مُصيِّر PDF حقيقي بـ`fpdf2` (Python خالص، بلا Chromium) ينتج ملف PDF **حقيقياً فعلياً** (`%PDF-...%%EOF` حقيقي، لا نص عارٍ بامتداد `.pdf`) من صفوف `core.verdicts` الحقيقية لهذه المراجعة. `run_render_pdf` يُدخل صفاً حقيقياً في `core.reports` (`format='pdf'`, `sha256` حقيقي) ويُبلغ `succeeded` — **أول مسار حقيقي في كل تاريخ المشروع يصل `core.audits.status='completed'` فعلاً** (كان `completed_with_limitations` دائماً عبر B8-B12).

**محدوديات مُفصَح عنها صراحة** (docstring الوحدة نفسها): بلا تشكيل عربي/RTL حقيقي (يعرض فقط حقول/أكواد إنجليزية، `arabic-reshaper`/`python-bidi` غير مُستعمَلين)؛ بلا تصميم (صفحة A4 عادية)؛ ليس Chromium (التصميم الإنتاجي النهائي المخطَّط في `apps/renderer/pyproject.toml`، لا يزال غير مبني).

**انحراف هندسي مُسجَّل:** اعتمادية داخل-العملية جديدة `tibyan-api`→`tibyan-renderer` (بدل بروتوكول `/agent/v1` منفصل كالماسح) — لا تخالف أي بوابة `import-linter` حقيقية اليوم (العقد المعاكس `api-never-imports-renderer` لم يُكتب قط)، لكنها تخالف نيّة العزل الكامل الموثَّقة في وصف الحزمة. `D-ENG-B12b-4`.

**الاختبار:** `apps/renderer/tests/test_render.py` (جديد، 3 اختبارات: ينتج PDF حقيقياً، يتعامل مع صفر أحكام، خالٍ من score/rating/grade/risk)؛ تحديث `test_lab_pipeline_e2e.py`/`test_public_api_e2e.py` (`completed` بدل `completed_with_limitations`، صف مانيفست/تقرير حقيقي)؛ تحديث `apps/web/src/__tests__/real-backend.e2e.test.tsx` (نفس التصحيح على الواجهة).

### #37 — لا استخراج LLM حقيقي — **لا يزال مفتوحاً، لا إصلاح ممكن اليوم**

فحص حي حقيقي (`TIBYAN_RUN_LIVE_LLM=1 uv run pytest -m live_llm -s`، نفس انضباط B5: اختياري صراحة، لا يُطبع أي قيمة مفتاح):
- **Gemini:** `LLMUnavailableError: transport error: ReadTimeout` — مهلة/حجب شبكي (أُعيد التحقق مرتين، نفس النتيجة)، نوع مختلف عن نفاد الرصيد.
- **DeepSeek:** `LLMQuotaExceededError: HTTP 402 Insufficient Balance` — مطابق تماماً لما وجدته B5.
- **Grok/xAI:** `LLMQuotaExceededError: HTTP 403` (حد الإنفاق الشهري) — مطابق تماماً لما وجدته B5.

لا مزوّد صالح اليوم (أولوية Gemini←DeepSeek←Grok بالكامل محجوبة). لم يُلمَس `run_extract_claims` — الشريحة الرفيعة بنص المختبر المعروف مسبقاً باقية كما هي، موثَّقة بدقة.

### #48/#33 — الإضافة لم تُحمَّل في متصفح حقيقي قط — **مُصلَح جزئياً**

**حاجز الشبكة الأصلي (CDN توزيع Playwright) زال فعلاً اليوم:** `npx playwright install chromium` نجح (تنزيل حقيقي 136.9MB عبر مرآة `akamai`/`verizon` بعد فشل أولي على المرآة الافتراضية). هذا يُغلِق الجزء "لا وصول شبكي" من #33/#48 تحديداً.

**عائقان جديدان مختلفان وُجدا بعد ذلك:**
1. ثنائي Chromium 131 المنزَّل **لا يُشغَّل فعلياً** على هذه الآلة: `chrome.exe --version` يرجع خطأ Windows حقيقي: *"The application has failed to start because its side-by-side configuration is incorrect"* — وقت تشغيل C++ مفقود/غير متوافق. لم يُصلَح (يتطلب تثبيت/تحديث نظام، يخالف قاعدة "لا تعديل إعدادات نظام").
2. التحوُّل إلى Microsoft Edge النظامي المثبَّت مسبقاً (`channel:"msedge"` في Playwright، مذكور صراحة في المهمة كبديل مقبول) كشف عائقاً ثانياً: `launchPersistentContext()`'s النقل الافتراضي (`--remote-debugging-pipe`) يتجمَّد صامتاً مع `msedge.exe` في هذه البيئة — مُثبَت بإعادة إنتاج مطابقة حتى **بلا أي علم تحميل إضافة إطلاقاً** (يعزل السبب عن منطق الإضافة نفسها تماماً). أُصلح بالتحويل إلى منفذ TCP حقيقي (`--remote-debugging-port` + `chromium.connectOverCDP()`).

**النتيجة الفعلية المُثبَتة (مرتين متتاليتين ناجحتين):** الإضافة الحقيقية (`apps/extension/dist/`، مبنية فعلياً بـ`npm run build`) تُحمَّل في Edge حقيقي بـ:
- صفر أخطاء console/manifest.
- service worker حقيقي يبدأ ويُسجَّل (`extensionId` ثابت ومُستنتَج من مسار `dist` الحقيقي — متوقَّع لإضافة غير مُعبَّأة).

**الجزء غير مُثبَت:** التفاعل الحقيقي الإضافي (حقن `detect.js` عبر `chrome.scripting.executeScript` والتقاط `DETECT_RESULT`) حاول تكراراً لكنه لم يستقر — السبب المُشخَّص: `context.serviceWorkers()[0]`/حدث `waitForEvent('serviceworker')` التقط أحياناً worker داخلياً لـEdge نفسه (مكوّنات Edge الخاصة، أعلامها `dashboardPrivate`/`entityExtractionPrivate`/إلخ ظهرت في `Object.keys(chrome)`)، لا worker الإضافة بالضرورة في لحظة `evaluate()` (احتمال إعادة تدوير service worker's الحقيقي لـMV3 بين لحظة الالتقاط ولحظة التنفيذ). غير مُثبَت بثقة كافية، **مُسجَّل كجزء غير مكتمل صراحة، لا كنجاح مزعوم.**

**سكربت محفوظ للمستقبل:** `apps/extension/scripts/verify-extension-load.mjs` (ليس جزءاً من `npm test`/CI، موثَّق docstring كامل بكل العوائق الثلاثة وحلولها).

**أثر جانبي يحتاج تنظيفاً من المالك:** عشرات عمليات `msedge.exe` يتيمة تراكمت أثناء هذا التشخيص التكراري (كل محاولة فاشلة تركت عملية Edge حيّة لم تُغلَق). طلب إنهائها برمجياً (`taskkill`/`Stop-Process`) **رُفض صراحة** من نظام صلاحيات الجلسة ("Destructive or Unwanted Actions") — لم يُحاول تجاوز هذا الرفض. **يحتاج المالك إغلاقها يدوياً** (مدير المهام → `msedge.exe` → إنهاء المهمة، أو إعادة تشغيل بسيطة).

### I10 — `core.manifests` بلا أي كاتب حقيقي — **مُصلَح**

`apps/api/tibyan/worker/manifest.py` (جديد): `write_manifest` تبني `Manifest` حقيقية (نموذج Pydantic المولَّد آلياً من `manifest.schema.json`) من صفوف المراجعة الحقيقية الموجودة فعلاً (`taxonomy_version`/`ruleset_version`/`prompt_set_version`/`authorization_ack`/`evidence_seal_hash` من `core.audits`، `legal_refs_used` من `core.verdict_legal_refs`⋈`ref.legal_refs` الحقيقيين)، وتكتبها إلى `core.manifests(manifest, manifest_sha256)` من `run_finalize` — المرحلة التي يصلها الآن **كل** تدقيق بفضل إصلاح #44 نفسه (ناجحاً أو فاشلاً فشلاً حرجاً).

**إفصاح صريح لخمسة حقول غير متتبَّعة بعد** (`chromium_version`/`agent_version`/`entity_registry_version`/`geoip_db_version`/`public_suffix_list_version`): سلسلة نصية صريحة `"unavailable: not tracked by any real code path yet"` — لا رقم إصدار مخترَع. `scan_profile`/`zero_window_and_decision_params` من الثوابت الحرفية لـ`sa_visitor_v1` المنصوص عليها "نهائي" في Analysis 4 §5.12(ج) (منسوخة، لا مخترَعة).

**الاختبار:** تحديث `test_lab_pipeline_e2e.py` (مراجعة ناجحة كاملة: صف مانيفست حقيقي، `Manifest.model_validate` يقبله، `manifest_sha256` مطابق لإعادة حساب حقيقي، `scan_profile` مطابق حرفياً لثوابت Analysis 4)؛ تحديث `test_pipeline_claim_validation.py` (مراجعة فاشلة: صف مانيفست أدنى حقيقي، `evidence_seal_hash=""`/`legal_refs_used=[]` صادقان لا مزيَّفان).

## 2. الانحدار الكامل (أُعيد تشغيله بالكامل بعد كل الإصلاحات)

| البوابة | النتيجة |
|---|---|
| `uv run pytest -q -m "not live_llm"` (باكند+renderer، DB حقيقي) | **2330 passed, 3 deselected** (كان 2325 في B12؛ +5 اختبارات جديدة، **صفر انحدار**) |
| `uv run ruff check .` | `All checks passed!` |
| `uv run mypy` | `Success: no issues found in 107 source files` |
| `PYTHONUTF8=1 uv run lint-imports` | `Contracts: 7 kept, 0 broken` |
| `python packages/schemas/codegen/generate.py --check` | نظيف |
| `npm run typecheck` (web+extension+schemas) | نظيف (3/3) |
| `npm run lint` | `0 problems` |
| `npm run format:check` | نظيف |
| `npx jscpd --config .jscpd.json` | نظيف |
| `npm test --workspace=apps/web` | **27/27** (بعد تحديث توقّع `completed`) |
| `npm test --workspace=apps/extension` | **66/66** (غير مُعدَّلة) |

الفشل الوحيد الذي ظهر أثناء العمل (`test_s1_honors_reject_through_the_full_real_b8_pipeline` عند تشغيله مع ملفات اختبار شقيقة معاً) **أُعيد إنتاجه أيضاً على الفرع الأصلي قبل أي تعديل** (`git stash`) — تلوّث عبر-ملفات مشترك في طابور `ops.jobs` موثَّق مسبقاً في `doc/DECISIONS.md#D-ENG-B9-3`، غير متعلق بإصلاحات هذه الجلسة، يمر بنجاح عند تشغيله منفرداً أو ضمن المجموعة الكاملة.

## 3. هل R1 جاهزة الآن؟

**أقرب بوضوح، لكن لا تزال محجوزة بعطل واحد حقيقي خارج السيطرة.** أربع من الفجوات الست أُغلِقت بالكامل (#44، #42/#52، #36، I10). الخامسة (#48/#33) تقدَّمت بشكل كبير وحقيقي (الإضافة تُحمَّل الآن فعلياً في متصفح حقيقي، النتيجة الأساسية التي طلبتها المهمة) لكنها لم تصل "تفاعل حقيقي كامل مُثبَت" بثقة تامة. السادسة (#37) محجوبة كلياً بظروف خارجية (رصيد/حجب شبكي لدى ثلاثة مزوّدين مختلفين)، لا شيء هندسي يمكن فعله هنا اليوم.

**الجاهز للعرض بثقة كاملة اليوم (حقيقي 100%، تحسَّن عن B12):** مسار الشريحة الحتمية الرقيقة الكامل الآن ينتهي بـ`completed` حقيقية (لا `completed_with_limitations`)، مع تقرير PDF حقيقي وresultات مانيفست إعادة تشغيل حقيقية، ورابط تقرير خادمي حقيقي بدل 404، وأي فشل حرج (بما فيه مدخلات مختبر خاطئة) يُنهي بوضوح وسرعة بدل التجمّد.

**التوصية:** الانتقال لـR2 منطقي الآن بثقة أعلى من B12 — الفجوة الوحيدة الباقية فعلياً تحت سيطرة المشروع جزئياً (#48/#33's التفاعل الكامل) صغيرة ومحدودة النطاق نسبياً؛ #37 يعتمد كلياً على عوامل خارجية (رصيد مزوّدين) لا على أي عمل هندسي متبقٍ هنا.
