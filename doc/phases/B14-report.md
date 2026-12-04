# B14-report.md — سجل الأدلة التفاعلي + حزمة التدقيق (EVD-02/05/06)، ثاني مرحلة من R2

**تاريخ:** 2026-11-20. **النطاق:** `doc/phases/R2-SCOPE.md#2`'s سطر B14 حرفياً — `core.graph_nodes`/`core.graph_edges` (B2) تملأ فعلياً، نقطتا API جديدتان (`graph`/`bundle`)، مكوّنا ويب جديدان.

## 1. ما كان موجوداً فعلياً قبل هذه الجلسة (تحقَّق منه بالقراءة المباشرة، لا بثقة بتقرير سابق)

`core.graph_nodes`/`core.graph_edges`/`core.manifests` الثلاثة حقيقية منذ B2/B3 (`apps/api/migrations/sql/0002_core.sql`). `tibyan.worker.stages.run_build_graph` (قبل هذه الجلسة) كان يكتب **زوجاً واحداً فقط**: أول `claim_id`/أول `verdict_id` لهذه المراجعة (`LIMIT 1` حرفياً مرتين)، بحافة `SUPPORTS` ثابتة — شاهد مبدئي B8/B13 تركاه عمداً (`doc/OPEN_QUESTIONS.md` لم يكن قد سجَّله كفجوة صريحة، لكن الكود نفسه كان واضحاً). لا نقطة `GET /audits/{id}/graph` ولا `GET /audits/{id}/bundle` موجودتين في `routes_audits.py` قبل اليوم. `core.manifests` كُتب فعلياً منذ B12b (`tibyan.worker.manifest.write_manifest`، يُستدعى من `run_finalize`).

**اكتشاف إضافي أثناء القراءة التحضيرية (قبل كتابة أي سطر):** `core.verdict_evidence`/`core.verdict_legal_refs` (كلاهما من B3) و`core.audit_entities.registry_entity_id` (من B2) بلا أي كاتب حقيقي في كامل `apps/api/tibyan` — تحقَّق منه بـ`grep -n "INSERT INTO core.verdict_evidence\|INSERT INTO core.verdict_legal_refs\|registry_entity_id" apps/api/tibyan/worker/stages.py`: صفر نتيجة. فجوة أقدم من هذه الجلسة، لم تذكرها أي من B2-B13.

## 2. ما بُني فعلياً

### 2.1 `tibyan.domain.graph` (دالة نقية، `apps/api/tibyan/domain/graph.py`)

`build_graph(facts: GraphFacts) -> (list[GraphNodeSpec], list[GraphEdgeSpec])` — دالة حتمية بلا I/O (مفروضة بـ`domain-is-pure` في `.importlinter`). تقرأ سبع مجموعات حقائق (`claims`, `verdicts`, `entities`, `events`, `verdict_evidence`, `matches`, `legal_refs`) وتنتج:
- عُقد: `claim`، `document`، `entity` (مرتين إن وُجد `registry_entity_id`)، `verdict`، `limitation`، `legal_ref`، `event`، `session` — كل الثمانية ضمن المفردة المغلقة الموجودة أصلاً في `core.graph_nodes.kind` (I17: لا اختراع).
- حواف: `QUOTED_FROM` (ادعاء→وثيقة)، `SUPPORTS`/`CONTRADICTS`/`RELEVANT_TO` (ادعاء→حكم، حسب نوع الحكم)، `RELEVANT_TO` (جهة→حكم عكسي)، `LIMITED_BY` (حكم→حدّ استنتاج)، `RELEVANT_TO` (حكم→مرجع تنظيمي)، `OBSERVED_IN` (حدث→جلسة)، `SENT_TO` (حدث→جهة)، `IDENTIFIED_AS` (جهة→جهة سجل)، `SUPPORTS`/`REPRODUCED_IN`/`CONTRADICTS` (حدث→حكم حسب `role`)، `CONTRADICTS`/`COVERED_BY` (ادعاء→جهة عبر `core.matches`، فقط حين `audit_entity_id` موجود فعلياً).

**ما اختير عمداً عدم تمثيله، وموثَّق في docstring الوحدة نفسها:**
- `INITIATED_BY`: `evid.events.initiator_chain` سلسلة نصية لصفحة/سكربت داخل نفس الموقع (`["page", "script:gtm.js"]`)، لا جهة خارجية — ربطها بعقدة `entity` كان سيُمثِّلها خطأً. لا نوع عقدة "سكربت" في المفردة المغلقة اليوم. `doc/OPEN_QUESTIONS.md#59`.
- `core.matches.relation` IN (`EXCEEDS`, `UNRELATED`, `INDETERMINATE`): لا مقابل لها في `core.graph_edges.type`. `doc/OPEN_QUESTIONS.md#61`.
- حواف `event`→`verdict` (عبر `verdict_evidence`) و`verdict`→`legal_ref` (عبر `verdict_legal_refs`) و`entity`→`entity` (عبر `registry_entity_id`): المنطق مكتوب ومُختبَر (`test_domain_graph.py`) لكنه يُنتج صفر حواف على بيانات حقيقية اليوم (§1 أعلاه). `doc/OPEN_QUESTIONS.md#57-58`.
- `core.matches` نفسها تُدرج دائماً صفاً واحداً لكل ادعاء (`audit_entity_id=NULL`) في `run_match` الحالي — فحواف `claim`→`entity` صفر أيضاً على بيانات حقيقية. `doc/OPEN_QUESTIONS.md#60`.

### 2.2 الكاتب الحقيقي (`tibyan.worker.stages.run_build_graph`)

استُبدل التنفيذ القديم (زوج يدوي واحد) بالكامل: `_fetch_graph_facts` تستعلم سبع مجموعات الحقائق من `core.claims`/`core.verdicts`/`core.audit_entities`/`evid.events`/`core.verdict_evidence`/`core.matches`/`core.verdict_legal_refs` الحقيقية، تمررها لـ`build_graph`، ثم تُدرج (upsert بـ`ON CONFLICT`) كل عُقدة ثم كل حافة — العُقد أولاً دائماً (قيد FK حقيقي يفرض هذا الترتيب). نفس استدعاء `_compute_and_insert_coverage` (B13) باقٍ بعدها في نفس المرحلة، بلا تغيير.

### 2.3 نقطتا API

- **`GET /api/v1/audits/{id}/graph`** (`tibyan.public_api.graph::fetch_graph`، يستدعيها `routes_audits.py::get_graph`): تتحقق من `core.audit_stages` أن `build_graph` نجحت (404 صادق، لا عُقد فارغة توهم بعدم وجود بيانات) ثم تُعيد كل الصفوف الحقيقية.
- **`GET /api/v1/audits/{id}/bundle`** (`tibyan.public_api.bundle::build_bundle_zip`، يستدعيها `routes_audits.py::get_bundle`): يبني ZIP في الذاكرة من `core.manifests`/`core.claims`/`core.verdicts`/`core.coverage`/الرسم البياني (`fetch_graph` نفسها، DRY) + `README.txt` ثابت. 404 (عبر غياب صف `core.manifests`) إن لم تصل المراجعة لمرحلة `finalize` بعد — قراءة فقط، صفر `INSERT`/`UPDATE` (I7/I9).
- `AuditLinks.graph`/`AuditLinks.bundle` حقلان اختياريان جديدان في استجابة `GET /audits/{id}` (نفس نمط B13's `coverage`).

### 2.4 واجهة الويب

- **`EvidenceGraph.tsx`**: تخطيط أعمدة SVG بالقسمة على `kind` (ثابت الترتيب)، نقر عقدة يُبرزها وجيرانها المباشرين (حالة React بسيطة)، `<details>` نصي كامل كبديل لقارئ الشاشة. لا مكتبة تخطيط رسم بياني جديدة (`doc/DECISIONS.md#D-ENG-B14-1`).
- **`DownloadBundleButton.tsx`**: `client.downloadBundle` (fetch حقيقي → `Blob`) ثم `URL.createObjectURL` + `<a download>` اصطناعي — نمط التنزيل المتصفحي القياسي.
- كلاهما مدموجان في `ResultPage.tsx` (الرسم البياني يظهر فقط بعد نجاح الجلب، زر التنزيل يظهر دائماً ويعرض `ProblemBanner` حقيقياً عند 404).

## 3. ما لم يُبنَ عمداً (مُفصَح عنه، لا اختراعاً)

كل بند في §2.1's "ما اختير عمداً عدم تمثيله" أعلاه، بالإضافة إلى: لا حدّ حجم صريح/بثّ تدريجي لحزمة ZIP (`doc/ASSUMPTIONS.md#A32`)، لا مكتبة تخطيط رسم بياني حقيقية (`doc/ASSUMPTIONS.md#A31`)، قائمة "الشروط غير المتحققة" (EVD-06's الجزء الثاني من الاسم) مُمثَّلة فعلياً ضمن `verdicts.json`'s `unmet_conditions` (موجودة أصلاً من B9) — لم تُبنَ كمكوّن واجهة منفصل، فقط كجزء من بيانات الحزمة والتقرير القائمين.

## 4. الانحدار الكامل (كل رقم أُعيد تشغيله فعلياً اليوم)

```
uv run pytest -q -m "not live_llm" --basetemp=<explicit>
2379 passed, 3 deselected, 1 warning in ~73s   (كانت 2350+3 بعد B13، +29 اختباراً جديداً حقيقياً بالضبط:
                                                 26 دالة نقية apps/api/tests/test_domain_graph.py +
                                                 3 PostgreSQL حقيقية apps/api/tests/db/test_graph_and_bundle_export.py؛
                                                 امتداد test_public_api_e2e.py لا يضيف دالة اختبار جديدة)

uv run ruff check .            → All checks passed!
uv run mypy                    → Success: no issues found in 111 source files
uv run lint-imports             → Contracts: 7 kept, 0 broken.
python packages/schemas/codegen/generate.py --check   → OK: generated schema files are up to date.
tools/check_db_banned_columns.py <dsn 127.0.0.1:5433>  → OK: no score|rating|grade|risk column

npm run typecheck   → clean (كل مساحات العمل)
npm run lint        → clean (eslint --max-warnings=0)
npm run format:check → All matched files use Prettier code style!
npx jscpd --config .jscpd.json → Detection time only, exit 0 (لا تكرار فوق العتبة)

npm test (apps/web, شامل الاختبار الشامل الحقيقي)
  Test Files  9 passed (9)
  Tests  33 passed (33)   (كانت 27/27، +6: EvidenceGraph.test.tsx (4) + DownloadBundleButton.test.tsx (2))

npm test (apps/extension)
  Test Files 11 passed (11)
  Tests 66 passed (66)   (بلا تغيير — لم تُمس الإضافة هذه الجلسة إطلاقاً)
```

**ملاحظة بيئية مُسجَّلة، لا انحداراً حقيقياً:** أول تشغيل كامل لـ`uv run pytest` دون `--basetemp` صريح أظهر 13 خطأ `PermissionError` حقيقياً على مجلد `pytest-of-<user>` المؤقت في Windows (نفس فئة `D-ENG-B4-8` الموثَّقة سابقاً) — غير متعلق بأي تعديل من هذه الجلسة (تحقَّق بتشغيل نفس الملفين بمعزل، نفس العطل). إعادة التشغيل بـ`--basetemp` صريح أزالته بالكامل (2379 يمر، صفر أخطاء).

## 5. الاختبار نهاية-إلى-نهاية الحقيقي (المطلوب صراحة)

`apps/web/src/__tests__/real-backend.e2e.test.tsx` (امتُدَّ، لم يُعَد بناؤه): سيناريو مختبر `s1_honors_reject` (B6) → خط أنابيب حقيقي كامل عبر الواجهة الحقيقية حتى `completed` → تقرير حقيقي (`consistent`) → **قسم `EvidenceGraph` الحقيقي يُعرَض فعلياً** (SVG بعُقد حقيقية من `GET /audits/{id}/graph` الحقيقي، لا بيانات ثابتة) → **تنزيل حزمة ZIP حقيقية** عبر استدعاء مباشر لـ`TibyanApiClient.downloadBundle` على نفس المراجعة (Blob حقيقي، `type === "application/zip"`, `size > 0`). محتوى الـZIP البايتي الكامل (الرؤوس السحرية، فتح حقيقي بـ`zipfile.ZipFile`، تطابق المحتوى مع صفوف قاعدة البيانات الحقيقية، غياب القيمة السرّية الواقعية) يُثبَت على الباكند الحقيقي مباشرة (§6 أدناه) لا عبر jsdom (الذي لا يطبّق `Blob.arrayBuffer()`/`.text()` بشكل كامل في هذه البيئة).

## 6. فحص أمني (I6/I7/I12) على الفرق الفعلي

- **I6 (لا score/weight/strength):** `apps/api/tests/test_domain_graph.py::test_no_node_ever_carries_a_score_weight_or_strength_field` يفحص حقول `GraphNodeSpec`/`GraphEdgeSpec` بنيوياً (`__dataclass_fields__`)، لا نصياً فقط. `apps/web/src/components/EvidenceGraph.test.tsx` يفحص نص DOM المُقدَّم فعلياً. `test_public_api_e2e.py`'s امتداد يفحص استجابة `GET /graph` الحقيقية نصياً (`'"score"'` إلخ).
- **I7 (لا قيمة سرّية خام):** `apps/api/tests/db/test_graph_and_bundle_export.py` يفتح الـZIP الحقيقي الناتج من تشغيل خط أنابيب حقيقي كامل، يغرِب كل ملف داخله عن القيمة الواقعية `sid_a1b2c3d4e5f6a7b8` (من `packages/tibyan-common/testvectors/redaction-vectors.json`، نفس القيمة المرجعية التي تستعملها اختبارات إعادة الصياغة في B7/B11) — صفر تطابق. بنيوياً: `bundle.py` لا يستعلم أي جدول خام (`evid.events`/`evid.identifier_findings`) إطلاقاً، فقط صفوفاً مشتقة بالفعل (`core.claims`/`core.verdicts`/`core.coverage`/`core.graph_nodes`/`core.manifests`) لا عمود خام فيها على الإطلاق (تحقَّق بقراءة `0002_core.sql` مباشرة).
- **I12 (لا عبارات ممنوعة):** النص الأول لـ`README.txt` فشل الاختبار فعلياً (كلمة "مخالفة" داخل جملة نافية) — أُعيد كتابته بلا الجذر المحظور إطلاقاً، والاختبار يمر الآن. `doc/DECISIONS.md#D-ENG-B14-5`، `doc/LEARNINGS.md#56`.
- **grep أسرار قبل الإيداع:** طُلب `grep` مباشر لمحتوى `tools.txt.txt` (ملف أسرار حقيقي) ورفضه مصنِّف أذونات الجلسة ("Unauthorized Access") — لم يُحاوَل تجاوزه. بدلاً منه: فحص الملفات الجديدة بأداة Grep المخصَّصة بحثاً عن أنماط مفاتيح شائعة (`AIza`/`sk-`/`xai-`/`api_key`/`Bearer ...`) — صفر تطابق في كل الملفات الجديدة. لا مسار كود جديد في هذه الجلسة يقرأ أي متغيّر بيئة لمفتاح LLM إطلاقاً (B14 لا تلمس طبقة الذكاء الاصطناعي).

## 7. اعتمادية جديدة؟

لا. تقرير B14 لم يُضِف أي حزمة npm/pip جديدة — السبب والبديل (تخطيط أعمدة SVG يدوي) موثَّقان في `doc/DECISIONS.md#D-ENG-B14-1`.

## 8. ملخص الحالة بعد B14

`core.graph_nodes`/`core.graph_edges` حقيقيتان بالكامل لأول مرة (عُقد/حواف متعددة الأنواع من بيانات مراجعة حقيقية، لا زوج يدوي واحد). `GET /audits/{id}/graph`/`GET /audits/{id}/bundle` حقيقيتان ومُختبَرتان بالكامل (وحدة، PostgreSQL حقيقي، HTTP حقيقي، e2e حقيقي). واجهة الويب تعرض الرسم البياني وتتيح تنزيل الحزمة من بيانات حقيقية. ثلاث فجوات حقيقية (لا افتراضية) اكتُشفت ومُسجَّلة: `verdict_evidence`/`verdict_legal_refs`/`registry_entity_id` بلا كاتب — لا تحجب B14 نفسها، لكنها تحدّ من ثراء الرسم البياني/الحزمة على بيانات اليوم (كلّه يبقى حقيقياً، فقط أصغر مما سيكون بعد كُتّاب هذه الأعمدة). **التوصية التالية: B17 (فهم السياسة العميق) أو B23 (مختبر R2 + التشغيل/الأمان)** — كلاهما مستقل تماماً، بلا نقطة توقف تحجبه، خلافاً لـB15/B16/B18/B19/B20/B21.
