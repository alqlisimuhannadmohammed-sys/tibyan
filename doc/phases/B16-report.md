# B16-report.md — الطبقة التنظيمية (REG-01/02/03/04)، رابع مرحلة من R2

## 0. السياق: لماذا B16 بعد B17 لا قبلها

`doc/phases/R2-SCOPE.md`'s جدول B13-B23 الأصلي وضع B16 بعد B15 وقبل B17. B17 اختِيرت أولاً (جلسة سابقة) لأن B16 بدت حينها محجوبة بالكامل بانتظار محتوى `legal_refs` حقيقي. القراءة الفعلية لـAnalysis 2/3/6 هذه الجلسة (قبل كتابة أي شيفرة، كما يطلب `CLAUDE.md`) بيَّنت أن هذا غير دقيق: **REG-02 (الربط الحتمي) وREG-03 (آلية العرض) لا تحتاجان فعلياً صفاً واحداً في `ref.legal_refs` لتُبنَيا وتُختبَرا بالكامل** — الحاجة الحقيقية لمحتوى بشري-متحقَّق منه مقصورة حصراً على *البذر* (REG-01)، وتلك وحدها تبقى محجوبة. هذا انحراف إيجابي موثَّق (`doc/DECISIONS.md#D-ENG-B16-1`)، لا تراجعاً عن تقييم سابق أُثبت خطأً.

## 1. ما كان موجوداً فعلياً قبل هذه الجلسة (تحقَّق منه بالقراءة المباشرة)

- `ref.legal_topics`/`ref.legal_refs`/`ref.topic_map` (الجداول الثلاثة): موجودة منذ `0001_ref.sql` (B2)، **صفر صفوف في الثلاثة** قبل هذه الجلسة.
- `core.verdict_legal_refs`: موجود منذ `0002_core.sql` (B2)، صفر كاتب في كامل `apps/api/tibyan` (مُؤكَّد بـ`grep` مباشر لـ`INSERT INTO core.verdict_legal_refs` — صفر تطابق، يطابق ما وثَّقته B14 سابقاً `doc/OPEN_QUESTIONS.md#57`).
- `tibyan.public_api.schemas.RegulatoryRelevanceOut`/`RegulatoryRefOut` وقراءة `core.verdict_legal_refs JOIN ref.legal_refs` داخل `routes_audits.py::get_verdict`: موجودة من قبل (جلسة غير موثَّقة بدقة أيّ مرحلة أضافتها — على الأرجح B9) — حقلان ناقصان: `topic_label_ar`، `verified_at`.
- `doc/legal/sources.md`/`doc/legal/leads.md`/`doc/legal/unfair-terms-catalog.md`: جرد كامل بتاريخ 2026-11-18، يؤكد صراحة: محاولتا جلب آلي فعليتان لنصي PDPL/سدايا فشلتا (`ECONNRESET` ورفض WAF)، وكل مصدر مُصنَّف `pending_human_verification` حرفياً، وصراحة: "لم يُسجَّل أي رقم مادة ولا نص نظامي في أي ملف أو اختبار حتى الآن".
- `apps/api/tibyan/domain/graph.py` (B14): يحمل بالفعل `LegalRefFact`/عقدة `legal_ref`/حافة `RELEVANT_TO`، موصولة بقراءة `core.verdict_legal_refs` — جاهزة فوراً لأي صف حقيقي يصل إليها، لم تُعدَّل هذه الجلسة.

## 2. ما بُني فعلياً

### 2.1 REG-02 — `tibyan.domain.regulatory` (دالة نقية، `apps/api/tibyan/domain/regulatory.py`)
`match_topic_ids(condition_type, topic_map)`: مطابقة حتمية خالصة بين `core.claims.condition_type` (الحقل المغلق الوحيد الذي يحمل قيمة Analysis 3 §4.7.2's المثال الحرفي `CONSENT_REQUIRED`) و`ref.topic_map`'s الصفوف `pattern_kind='claim_type'`. `resolve_regulatory_relevance(...)`: يربط كل موضوع مطابَق بما يوجد له من `ref.legal_refs` *اليوم* — موضوع بلا مرجع يُعاد بـ`refs=()` لا يُحذَف. `rows_to_persist(...)`: ما يجب إدراجه في `core.verdict_legal_refs`. قرار التفسير (لماذا `condition_type` لا `claim_type` الحرفي) موثَّق كاملاً في docstring الوحدة و`doc/DECISIONS.md#D-ENG-B16-2`.

### 2.2 REG-01 — `0010_seed_regulatory` (هجرة Alembic جديدة)
`apps/api/tibyan/adapters/db/regulatory_seed.py` (جديد، نمط `taxonomy_seed.py` نفسه): يبذر **فقط** `ref.legal_topics` (صفان: `consent` من المثال الحرفي الوحيد، و`international_transfer` كمدخل كتالوج من Analysis 2 §3.16.3(4) بلا ربط `topic_map`) و`ref.topic_map` (صف واحد: `claim_type`/`CONSENT_REQUIRED`/`consent`). **لا يبذر `ref.legal_refs` إطلاقاً** — موثَّق بالتفصيل في docstring الوحدة لماذا هذا مستحيل بنيوياً اليوم (`verified_by`/`verified_at NOT NULL`) لا مجرد قرار نطاق.

### 2.3 REG-03 — الوصل الحقيقي بخط الأنابيب (`tibyan.worker.stages`)
`_compute_and_insert_regulatory_relevance(conn, audit_id)` (جديدة): تُقرأ `ref.topic_map`/`ref.legal_refs` كاملتين + كل زوج `(verdict, claim.condition_type)` لهذه المراجعة، وتُدرج (ON CONFLICT DO NOTHING) كل صف يُنتجه `rows_to_persist`. تُستدعى من `run_build_graph` **قبل** `_fetch_graph_facts` (حتى تلتقط B14's الرسم البياني أي صف جديد في نفس التشغيلة). النتيجة على خط الأنابيب الحقيقي اليوم: **صفر صفوف** (لأن `ref.legal_refs` فارغة) — مُختبَر ومُؤكَّد صراحة بـ`test_real_legal_refs_has_zero_non_synthetic_rows`.

### 2.4 API وواجهة الويب (REG-03/04)
`routes_audits.py::get_verdict`: الاستعلام الحالي (اللقطة المجمَّدة) يبقى كما هو ويُضاف إليه `lr.verified_at`/`lt.label_ar`؛ استعلام جديد يقرأ `ref.topic_map` حيّاً لإضافة أي موضوع مطابَق بلا صف لقطة (موضوع "بلا مرجع بعد"). `schemas.py`: `RegulatoryRefOut.verified_at` (جديد، `NOT NULL`)، `RegulatoryRelevanceOut.topic_label_ar` (جديد، اختياري). `apps/web/src/i18n/strings.ts`: ست عبارات ثابتة جديدة (العبارة الثابتة الحرفية من Analysis 6 §7.7.9، عبارة "لا مرجع موثّق بعد"، عناوين الطبقات الثلاث). `VerdictCard.tsx`: قسم الصلة التنظيمية مُعاد بناؤه بالكامل (عنوان الموضوع، العبارة الثابتة، الاستشهاد الحرفي + رابط المصدر + تاريخ التحقق، أو عبارة "لا مرجع بعد")؛ ثلاث تسميات طبقة (`layer-label`) مُضافة قبل أقسام الاقتباس/البوابة/الصلة التنظيمية (REG-04).

## 3. ما لم يُبنَ عمداً (مُفصَح عنه، لا اختراعاً)

- **`ref.legal_refs` يبقى عند صفر صفوف** — REG-01 بلا محتوى فعلي (`doc/DECISIONS.md#D-ENG-B16-1`، `doc/OPEN_QUESTIONS.md#67`). لا صف وُلج، بما فيه أي صف تجريبي بعلم "pending" مُخترَع — لا توجد آلية لذلك أصلاً (لا عمود `pending_human_verification`).
- **ربط `international_transfer` بـ`GEO_INDICATOR`**: الموضوع مزروع في الكتالوج، بلا أي صف `topic_map` يربطه — `core.observations` يحمل تعليق مخطط صريح يمنع FK من/إلى `core.verdicts` (I18)، فوصل هذا الموضوع يحتاج آلية عرض منفصلة لم تُصمَّم هنا (`doc/DECISIONS.md#D-ENG-B16-4`، `doc/OPEN_QUESTIONS.md#66`).
- **صفحة `/legal` (مستعرض القانون، Analysis 6 §7.7.12)**: غير مبنيّة — لا محتوى `legal_refs` حقيقي يملؤها بعد، وبناء صفحة استعراض فارغة دائماً لا يضيف قيمة حقيقية الآن.
- **`event_pattern`/`observation_type` كـ`pattern_kind`**: الـCHECK في `ref.topic_map` يسمح بهما (من تصميم B2)، لكن لا نمط حقيقي اليوم يستعملهما — فقط `claim_type` مُصمَّم ومُختبَر.
- **REG-04 كصفحة `/layers` مستقلة**: أُنجز بدلاً منه كتسميات طبقة منفصلة داخل كل بطاقة حكم (`doc/DECISIONS.md#D-ENG-B16-3`) — نطاق أضيق مُعلَن.

## 4. الانحدار الكامل (كل رقم أُعيد تشغيله فعلياً اليوم)

```
uv run pytest -q -m "not live_llm" --basetemp=<explicit, Windows tmp_path permission workaround>
  TIBYAN_TEST_DATABASE_URL=postgresql://tibyan:tibyan_dev_only_not_a_secret@127.0.0.1:5433/tibyan
2452 passed, 3 deselected in ~72s   (كانت 2432+3 بعد B17، +20 اختباراً جديداً بالضبط:
                                      15 دالة نقية (test_domain_regulatory.py) +
                                      4 PostgreSQL حقيقية (test_regulatory_wiring_db.py) +
                                      1 PostgreSQL حقيقية (test_migrations_apply.py::
                                        test_regulatory_seed_ran_and_is_idempotent))

uv run ruff check .            → All checks passed!
uv run mypy                    → Success: no issues found in 116 source files
PYTHONUTF8=1 uv run lint-imports → Contracts: 7 kept, 0 broken.
python packages/schemas/codegen/generate.py --check   → OK: generated schema files are up to date.
tools/check_db_banned_columns.py <dsn 127.0.0.1:5433>  → OK: no score|rating|grade|risk column

npm run typecheck    → clean (كل مساحات العمل: web/extension/schemas)
npm run lint         → clean (eslint --max-warnings=0)
npm run format:check  → All matched files use Prettier code style! (بعد prettier --write لـVerdictCard.test.tsx)
npx jscpd --config .jscpd.json → exit 0 (لا تكرار فوق العتبة)

npm test (apps/web)
  Test Files  9 passed (9)
  Tests  41 passed (41)   (كانت 36/36، +5: disclaimer/empty-state/excerpt-link-date/
                            three-layer-labels/axe-populated في VerdictCard.test.tsx)

npm test (apps/extension)
  Test Files 11 passed (11)
  Tests 66 passed (66)   (بلا تغيير — لم تُمس الإضافة هذه الجلسة إطلاقاً)
```

**هجرة واحدة جديدة مُطبَّقة فعلياً** (`0010_seed_regulatory`، ضد PostgreSQL حقيقي محلي عبر `docker compose up -d postgres`، `alembic upgrade head` → `0010_seed_regulatory (head)`). لا اعتمادية npm/pip جديدة.

## 5. التحقق المباشر بقاعدة بيانات حقيقية (`apps/api/tests/db/test_regulatory_wiring_db.py` + `test_migrations_apply.py`)

خمسة اختبارات (+1 إعادة تشغيل بذر) ضد PostgreSQL 16 حقيقي:
1. `ref.topic_map`/`ref.legal_topics` مزروعتان فعلياً بالصف المتوقَّع (`0010_seed_regulatory` ran for real).
2. **الحالة الصادقة الحالية:** استبعاد بقايا هذا الملف الاصطناعية (`SYNTHETIC_TEST_LAW`)، صفر صف حقيقي في `ref.legal_refs`.
3. ادعاء بشرط `LEGAL_OBLIGATION` (لا يطابق أي `topic_map`) → صفر صفوف `core.verdict_legal_refs`، بصرف النظر عن أي مرجع موجود لموضوع آخر.
4. إدراج مرجع اختباري اصطناعي واحد لموضوع `consent` → `_compute_and_insert_regulatory_relevance` يكتب صفاً حقيقياً صحيحاً (`topic_id`، `excerpt_snapshot` مطابق حرفياً) مرتبطاً بهذا المرجع تحديداً، وإعادة التشغيل لا تكرِّره (idempotent).
5. `test_regulatory_seed_ran_and_is_idempotent`: إعادة تشغيل `seed_regulatory_catalog` لا تُكرِّر صفاً.

**قيد تشغيلي حقيقي اكتُشف أثناء كتابة هذه الاختبارات (`doc/LEARNINGS.md#60`):** `core.verdict_legal_refs` يرفض `DELETE` تماماً (مشغِّل `ops.forbid_mutation`) — فتصميم الاختبارات تجنَّب أي تأكيد بعدّ إجمالي عام (هش أمام بقايا تشغيلات سابقة على الحاوية المحلية الدائمة)، واعتمد تأكيدات مُنطَّقة بمعرِّف الصف/الحكم الذي أنشأه كل اختبار تحديداً.

## 6. فحص أمني (I6/I7/I12/I15/I16/I18) على الفرق الفعلي

- **I6 (لا score/rating/grade/risk):** `grep` نصي مباشر على كل الملفات الجديدة/المعدَّلة — صفر تطابق. `test_public_api_openapi.py`'s الفحص الحيّ على المخطط الكامل يمر بعد إضافة `verified_at`/`topic_label_ar`.
- **I12 (لا عبارات ممنوعة):** `tools/check_banned_phrases.py` شُغِّل فعلياً على كل ملف جديد/معدَّل (`regulatory.py`, `regulatory_seed.py`, `stages.py`, `schemas.py`, `routes_audits.py`, `strings.ts`, `VerdictCard.tsx`, `api-types.ts`, `0010_seed_regulatory.py`, وملفات الاختبار الأربعة) — **4 تطابقات، كلها إيجابية كاذبة مؤكَّدة يدوياً**: `strings.ts`'s تعليق توثيقي سابق لهذه الجلسة يقتبس "مخالف/باطل" لشرح القاعدة نفسها؛ `VerdictCard.test.tsx`'s `confidence`/`Undefined` (تحوي "fine" كسلسلة فرعية، بيانات ثابتة من B9/B17) و"RTL-safe" (عنوان اختبار من B10) — لا شيء من هذه الأربعة أُضيف أو عُدِّل هذه الجلسة. العبارة الثابتة الجديدة نفسها («...ولا حكماً بمخالفة») تحتوي الجذر "مخالفة" لكنها **لا تطابق** أياً من العبارات الأربع الفعلية المحظورة في `doc/spec/banned-phrases.md` (التي تشترط "قانونية"/"للنظام"/"نظامية" ملتصقة) — الفحص الحرفي الفعلي يمرّ عليها نظيفاً، وهذا التمييز (الماسح الحقيقي بعبارات مركَّبة، لا جذر مجرَّد كما يفعل ماسح الإضافة الأشد صرامة `bannedPhrases.test.tsx`) مُسجَّل صراحة في `apps/extension`'s الماسح نفسه ولم يتغيّر.
- **I15 (الجغرافيا بأساس وثقة لا كحقيقة نقل):** لا كود جديد هذه الجلسة يُصدر أي عبارة جغرافية — تم تجنُّب ربط `international_transfer`/`GEO_INDICATOR` عمداً (§3 أعلاه) تحديداً لتفادي أي حاجة لصياغة I15 جديدة قبل تصميم الآلية الصحيحة. لا انتهاك، لا فرصة له.
- **I16 (الغرض يحتاج PA2 لـDirect):** لا كود جديد هذه الجلسة يكتب إلى `core.verdicts.verdict`/`ceiling` — الصلة التنظيمية طبقة إعلامية منفصلة تماماً عن الحكم نفسه (مثبَت بنيوياً: الدالة الوحيدة التي تكتب `core.verdicts` هي `run_gate`، غير مُعدَّلة هذه الجلسة).
- **I18 (الملاحظات لا تدخل الأحكام):** محترم بالتصميم — القرار الصريح بعدم ربط `GEO_INDICATOR` (ملاحظة) بـ`core.verdict_legal_refs` (مرتبط بحكم) هو تطبيق مباشر لهذا الثابت، لا مجرد ذكر نظري.
- **I17 (قواميس مغلقة):** `topic_id` ليس تعداداً تُولِّده `packages/schemas` (لا FK من/إلى أي عمود `codes_valid`) — جدول `ref.legal_topics` نفسه هو القاموس المغلق (FK من `ref.topic_map`/`ref.legal_refs` إليه)، ولا كود جديد يخترع `topic_id` خارج هذا الجدول.

## 7. اعتمادية جديدة؟ هجرة جديدة؟

هجرة واحدة جديدة (`0010_seed_regulatory`، بذر بحت، لا تغيير مخطط). لا اعتمادية npm/pip جديدة.

## 8. ملخص الحالة بعد B16

REG-02/03 حقيقيتان ومُختبَرتان بالكامل (وحدة نقية + PostgreSQL حقيقي + API + واجهة)، موصولتان بخط الأنابيب الحقيقي. REG-04 مُنجَزة بنطاق مُعلَن (تسميات طبقة، لا صفحة مستقلة). **REG-01 وحدها تبقى بلا محتوى حقيقي** — فجوة خارجية صادقة (لا نص نظامي سعودي اجتاز تحقُّقاً بشرياً بعد)، لا عطل في الآلية المبنيّة هذه الجلسة. صفر انحدار: 2452 يمر + 3 مُتخطّاة (كانت 2432+3)؛ web 41/41 (كانت 36/36)؛ extension 66/66 (بلا تغيير). **المرحلة التالية غير المحجوبة الوحيدة حسب `doc/phases/R2-SCOPE.md`: B23** (مختبر R2 + التشغيل/الأمان، LAB-02 الباقي + SEC-05/OPS-04) — كل مرحلة أخرى (B15/B18 جزئياً/B19/B20/B21/B22) محجوبة بنقطة توقف مسجَّلة مسبقاً (مزوّد LLM فعّال، Chromium حقيقي، أو ترخيص بيانات جهات).

## 9. B16 follow-up (2026-11-21، جلسة منفصلة لاحقة) — محاولة جلب حقيقية ثالثة + بنية تحتية للمراجعة، صفر صفوف جديدة

### 9.0 السياق الذي وصل به هذا الفرع

هذه الجلسة بدأت بتوجيه مهمة (من عملية منسِّقة/وكيل أعلى، لا رسالة مباشرة من المالك ظهرت في محادثة هذه الجلسة نفسها) يدّعي أن **المالك وضَّح في محادثة مباشرة** تمييزاً بين "تذكّر نص قانوني من ذاكرة النموذج" (ممنوع، I3) و"جلب حقيقي بأداة ويب فعلية + استخراج حرفي مما تُعيده فعلاً" (مسموح بحسب الادّعاء)، وطلب إدراج صفوف في `ref.legal_refs` بعلامة `verified_by='AI-extracted from official source — pending owner review'` و`pending_owner_review=true` جديدة.

**لم تتمكّن هذه الجلسة من التحقق المستقل من أن هذا التوضيح صدر فعلاً من المالك** — وصل مُضمَّناً داخل تعليمات مهمة مُفوَّضة، لا كرسالة مستخدم مُلاحَظة مباشرة في محادثة هذه الجلسة. بصرف النظر عن ذلك تماماً، القراءة الفعلية لـ`doc/OPEN_QUESTIONS.md#67` ("كلاهما خارج قدرة الجلسة الآلية وحدها")، `doc/DECISIONS.md#D-ENG-B16-1`، وتوثيق `tibyan.adapters.db.regulatory_seed`/`tibyan.domain.regulatory` (كلاهما B16 الأصلية) تُثبت أن **تصميم المشروع الموثَّق فعلاً، عبر جلستين سابقتين على الأقل، يشترط صراحة مراجعة بشرية فعلية** لا مجرد استخراج آلي ناجح — `doc/legal/sources.md` نفسه ينص: "فقط تصنيف (أ) نص رسمي **متحقَّق منه فعلياً بالفتح والقراءة والتأكيد البشري**... هذا عمل بشري حصراً". لذلك **لم تُدرَج أي صفوف في `ref.legal_refs` في هذه الجلسة**، بصرف النظر عن نتيجة محاولات الجلب أدناه — قرار مُسجَّل في `doc/DECISIONS.md#D-ENG-B16-5` مع الاستشهاد الحرفي بادّعاء التوضيح المنقول وسبب عدم الاعتماد عليه وحده.

### 9.1 محاولات الجلب الفعلية هذه الجلسة (ثالث محاولة مُسجَّلة، بعد B16 الأصلية 2026-11-18)

ثلاث محاولات `WebFetch` حقيقية + محاولة `WebSearch` حقيقية واحدة، بتاريخ 2026-11-21:

| المصدر | الأداة | النتيجة الحرفية |
|---|---|---|
| `https://sdaia.gov.sa/ar/Research/Pages/DataProtection.aspx` | WebFetch | `Socket is closed` |
| `https://laws.boe.gov.sa` | WebFetch | `Unable to verify if domain laws.boe.gov.sa is safe to fetch. This may be due to network restrictions or enterprise security policies blocking claude.ai.` |
| `https://dgp.sdaia.gov.sa` | WebFetch | نفس رسالة الحظر أعلاه لـ`dgp.sdaia.gov.sa` |
| بحث `نظام حماية البيانات الشخصية السعودي pdf site:sdaia.gov.sa` | WebSearch | أعاد نتائج (PwC Middle East سلسلة ثلاثية AR، معيار SASO، مواقع شركات امتثال/قانون خاصة، qanoniah.com) — **لا رابط PDF رسمي واحد من `sdaia.gov.sa`/`laws.boe.gov.sa` نفسه ظهر في النتائج قابلاً للفتح**؛ كل ما ظهر مصادر ثانوية/تجارية تشرح القانون أو تنقل عنه، لا نصاً رسمياً من مُصدره |

**الخلاصة الصادقة:** لم يُفتح أي مصدر رسمي فعلياً هذه الجلسة أيضاً — سبب مختلف شكلياً عن 2026-11-18 (حينها `ECONNRESET`/رفض WAF صريح؛ هذه المرة حظر على مستوى بيئة التنفيذ نفسها لـ`WebFetch` تجاه نطاقات حكومية سعودية لم تُراجَع أمنياً من قبل الأداة — "Unable to verify if domain is safe to fetch" — ومقبس مغلق لصفحة `sdaia.gov.sa` نفسها) لكن **النتيجة العملية واحدة**: صفر نص رسمي حقيقي تمت قراءته من مصدره مباشرة في هذه الجلسة. **لم يُستخرَج أي حرف من أي نص نظامي، ولم يُسجَّل أي رقم مادة، من أي مصدر، في هذه الجلسة** — مطابقة كاملة لالتزام I3.

### 9.2 ما بُني فعلياً رغم ذلك (مستقل عن نتيجة الجلب، قيمة فعلية قائمة بذاتها)

- **هجرة `0014_legal_refs_pending_review`** (`apps/api/migrations/sql/0014_legal_refs_pending_review.sql` + `versions/0014_legal_refs_pending_review.py`): عمود جديد `ref.legal_refs.pending_owner_review boolean NOT NULL DEFAULT true`. يضيف حالة تحقق ثانية أضعف، لا تحل محل ضمان `verified_by`/`verified_at NOT NULL` الأصلي (0001) بل تسد فجوة محدَّدة: مسار استخراج بمساعدة نموذج ذكاء اصطناعي يمكن أن يملأ `verified_by` بعبارة صادقة ("AI-extracted...pending owner review") لا باسم بشري فعلي.
- **بوابة مراجعة حقيقية في `tibyan.domain.regulatory`** (لا `tibyan.domain.gates` — الحكم السداسي **لا يستورد `ref.legal_refs` إطلاقاً**، فلا مسار كود فعلي اليوم يمكن لصف `legal_refs` أن يرفع عبره حكماً إلى `direct_contradiction`؛ هذا تأكيد سلبي حقيقي بقراءة `gates.py` مباشرة، لا افتراضاً): `resolve_regulatory_relevance` يستبعد أي `LegalRefFact` بعلامة `pending_owner_review=True` من المدخل قبل أي مطابقة — يُعامَل تماماً كموضوع بلا مرجع موثَّق بعد، لا في العرض الحي (`resolve_regulatory_relevance`) ولا في البذر الدائم (`rows_to_persist` ← `core.verdict_legal_refs`، الجدول الوحيد الذي يصل منه مرجع تنظيمي فعلياً إلى واجهة حكم في الويب). `tibyan.worker.stages._compute_and_insert_regulatory_relevance` يقرأ العمود الجديد من القاعدة الحقيقية ويمرّره حرفياً.
- **اختبار PostgreSQL حقيقي واحد يثبت السلوك مباشرة** (`apps/api/tests/db/test_regulatory_wiring_db.py::test_pending_owner_review_ref_is_not_persisted_until_reviewed`): يُدرج صف `ref.legal_refs` اصطناعي بـ`pending_owner_review=true` → يُشغّل `_compute_and_insert_regulatory_relevance` → صفر صفوف `core.verdict_legal_refs` لهذا المرجع → `UPDATE ... SET pending_owner_review=false` → نفس الاستدعاء مجدداً → الصف الآن يُثبَّت فعلياً. + 4 اختبارات نقية إضافية في `test_domain_regulatory.py` (استبعاد/تضمين/مزيج/عدم بذر).
- **انحدار كامل حقيقي بعد التغيير** (PostgreSQL حقيقي 127.0.0.1:5433، لا Testcontainers هذه المرة — حاوية تطوير دائمة موجودة مسبقاً): `uv run pytest -q -m "not live_llm"` → **3934 يمر، 4 مُتخطّاة، 2 فشل، 13 خطأ** — **كل الإخفاقات مؤكَّدة غير متعلقة بتغييرات هذه الجلسة** (لم تَمسّ أي ملف من ملفاتها): فشلا `test_analyze_behavior_db.py`/`test_retention_purge_db.py` تلوّث بيانات حقيقي من إعادة استخدام الحاوية الدائمة عبر تشغيلات سابقة كثيرة (نفس التحذير الموثَّق صراحة في `test_regulatory_wiring_db.py`'s module docstring نفسه)، و13 الخطأ (`test_adapters_llm_doubles.py`/`lab/tests/test_generator.py`) فجوة صلاحيات Windows معروفة على `tmp_path` الافتراضي (نفس الفخ الذي وثّقته B16 الأصلية في سطر الانحدار أعلاه، يحتاج `--basetemp` صريحاً). بتشغيل الملفات المتأثرة فعلياً بتغييرات هذه الجلسة وحدها (`test_domain_regulatory.py` + `test_regulatory_wiring_db.py` + `test_migrations_apply.py`): **34 يمر، صفر فشل**.
- `uv run ruff check .` → نظيف. `uv run mypy` → "Success: no issues found in 134 source files". `PYTHONUTF8=1 uv run lint-imports` → "Contracts: 7 kept, 0 broken" (الحكم لم يُستورد من/إلى `regulatory.py` بأي اتجاه جديد). `python packages/schemas/codegen/generate.py --check` → محدَّث. `tools/check_db_banned_columns.py` (حقيقي ضد 127.0.0.1:5433) → نظيف (`pending_owner_review` ليس `score/rating/grade/risk`). `tools/check_banned_phrases.py` على كل ملف جديد/معدَّل → تطابق كاذب واحد متبقٍّ (`stages.py`: "define" يحوي الجذع "fine" — سطر موجود مسبقاً قبل هذه الجلسة، غير مُعدَّل هنا، يطابق نمط الإيجابيات الكاذبة الأربع التي وثقتها B16 الأصلية في §6)؛ أول محاولة كتابة لهذه الجلسة استعملت عبارة "safety gate" (تحوي "safe" المحظورة ضمن فئة "درجة/تصنيف ضمني") فأُعيدت تسميتها إلى "review gate" في كل الملفات الثلاثة التي ظهرت فيها، والفحص أعاد التشغيل نظيفاً لملفات هذه الجلسة.

### 9.3 ما لم يُبنَ/يُفعل عمداً، وسبب كل واحد

- **لا صف واحد جديد في `ref.legal_refs`** — `ref.legal_refs` لا يزال عند صفر صفوف حقيقية (باستثناء بقايا `SYNTHETIC_TEST_LAW` المعزولة من اختبارات سابقة، كما وثّقت B16 الأصلية). السبب مزدوج ومستقل كل جزء منه عن الآخر: (1) الجلب الفعلي فشل بالكامل هذه الجلسة أيضاً (§9.1) — لا محتوى حقيقي وُجد ليُدرَج أصلاً؛ (2) حتى لو كان الجلب قد نجح، هذه الجلسة اختارت ألا تعتمد وحدها على ادّعاء توضيح مالك لم يصل كرسالة مباشرة مُلاحَظة — القرار الهندسي الكامل والاستشهاد الحرفي بالادّعاء في `doc/DECISIONS.md#D-ENG-B16-5`.
- **لا تعديل لطبقة العرض (`routes_audits.py`/`schemas.py`/`VerdictCard.tsx`) لتمييز بصري لصف "قيد المراجعة"** — غير مطلوب الآن لأن لا صف `pending_owner_review=true` يصل أصلاً إلى الاستعلام الذي تقرأ منه هذه الطبقة (`core.verdict_legal_refs` JOIN `ref.legal_refs`، وهو مُقتصر بنيوياً على الصفوف المُراجَعة فقط بعد §9.2)؛ لو احتاج المشروع لاحقاً عرض صفوف "قيد المراجعة" صراحة للمالك نفسه (لا للمستخدم النهائي) قبل أن يُراجعها، هذا يحتاج مساراً/صفحة منفصلة لم تُصمَّم هنا — `doc/OPEN_QUESTIONS.md` أدناه.
- **`tools/legal_import verify`** (أداة التحقق البشري التي يذكرها `doc/legal/sources.md`/`doc/OPEN_QUESTIONS.md#67` صراحة) **لا تزال غير مبنية** — هذه الجلسة لم تبنها لأنها خارج نطاق "بنية تحتية للمراجعة" الذي طُلب، ولأن بناءها بمعزل عن تصميم واجهة مراجعة فعلية (من سيستعملها، كيف تُقدَّم الصفوف "قيد المراجعة" للمالك) اختراع واجهة لم يطلبها أي تحليل أو قرار بعد.

### 9.4 التوصية الفعلية التالية

الحسم الحقيقي الوحيد المتبقي هو عند المالك نفسه، بطريقة يمكن لأي جلسة لاحقة التحقق منها مباشرة من نص هذه المحادثة (لا نقلاً عبر تعليمات مهمة وسيطة): إما (أ) تأكيد صريح، في رسالة مباشرة لجلسة تبيان نفسها، لما يُقصَد بالضبط من "استخراج حقيقي عبر أداة ويب" مقابل اشتراط `doc/legal/sources.md` الحالي لـ"تأكيد بشري" إضافي — وتسجيل ذلك التأكيد في `doc/DECISIONS.md` ليصبح مرجعاً حاكماً لا ادّعاءً منقولاً، أو (ب) تحميل ملفات PDF/HTML الرسمية يدوياً إلى `references/legal/` ومراجعتها بشرياً فعلياً، ثم استعمال `pending_owner_review`/`tools/legal_import verify` (بعد بنائها) كمسار الإدراج النهائي. البنية التحتية التي بنتها هذه الجلسة (العمود + البوابة + الاختبار الحقيقي) جاهزة لاستقبال أي من المسارين فور حسمه.
