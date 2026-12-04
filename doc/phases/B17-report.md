# B17-report.md — فهم السياسة العميق (POL-08/09/10)، ثالث مرحلة من R2

**تاريخ:** 2026-11-20. **النطاق:** `doc/phases/R2-SCOPE.md#2`'s سطر B17 حرفياً — POL-08 (مكتبة أنماط الغموض)، POL-09 (اكتشاف التناقضات الداخلية)، POL-10 (تقطيع ذكي للسياسات الطويلة).

## 1. ما كان موجوداً فعلياً قبل هذه الجلسة (تحقَّق منه بالقراءة المباشرة، لا بثقة بتقرير سابق)

`tibyan.domain.gates.FwdFacts` يحمل حقلي `defeating_vagueness`/`internal_contradiction` منذ B4 (`decide_forward` يقرأهما فعلياً في فروع حقيقية)، لكن `tibyan.worker.stages.run_gate` كان يمرر **كليهما ثابتين `False` دائماً** — `grep` مباشر أكَّد عدم وجود أي كاشف حقيقي لأي منهما عبر كامل `apps/api/tibyan`. `core.claims.vagueness_flags` (عمود `text[]` من B2) و`core.contradictions` (جدول كامل من B2) موجودان في `0002_core.sql` بلا أي `INSERT`/`UPDATE` حقيقي إليهما. `doc/spec/vagueness-relevance.md` كان **مُشاراً إليه** من `doc/spec/gates.md` (B4) كجدول "ابتدائي يُعاير" لكنه لم يُكتب فعلياً قط. قاموسا `vagueness-codes.schema.json`/`ambiguity-basis-codes.schema.json` (المفردتان المغلقتان الكاملتان) موجودان منذ B2 بثمانية/ثلاثة أكواد على التوالي، جاهزان للاستهلاك دون أي تعديل. لا جدول/عمود لتخزين "مقاطع" POL-10 — التقسيم مصمَّم أصلاً (Analysis 4 §5.3د) كخطوة تغذية داخل الذاكرة لسلسلة استخراج لحظي، لا كتابة دائمة.

## 2. ما بُني فعلياً

### 2.1 POL-08 — `tibyan.domain.vagueness` (دالة نقية، `apps/api/tibyan/domain/vagueness.py`)

- `detect_vagueness_flags(quote_text) -> frozenset[str]`: كاشف معجمي حقيقي (`LEXICON`، عربي/إنجليزي) لسبعة من الأعلام الثمانية (`V.GENERIC_TEMPLATE` بلا كاشف معجمي موثوق اليوم، مُفصَح عنه صراحة بدلاً من اختراع واحد).
- `is_defeating(flags, predicate_id) -> bool`: ينفّذ جدول Analysis 5 §6.5.6 حرفياً (خمسة أعلام مُبطِلة: `V.HEDGE`/`V.DISCRETION`/`V.UNDEF_PARTNER`/`V.OPEN_LIST`/`V.OPEN_PURPOSE`) على "محمولات الاتصال/المعرّفات" — تفسير هندسي مُعلَن لهذا المصطلح بخمسة محمولات اسمها يتضمن `CONN`/`ID` (`doc/DECISIONS.md#D-ENG-B17-1`، لا نص تحليل حرفي للقائمة).
- `confirm_model_flag(trigger_text, quote_text) -> bool`: قاعدة "صدى" Analysis 4 §5.3هـ.4 (علَم النموذج يُحتفظ به فقط إن وُجد نص محفِّزه حرفياً في الاقتباس) — جاهزة لاستخراج LLM حقيقي حين يصل، لا تُستدعى اليوم (لا استخراج حي).
- `doc/spec/vagueness-relevance.md` (جديد): يوثّق الجدول/التفسير/المعجم/الحدود كاملة — يغلق فجوة إشارة بلا مصدر من B4.

### 2.2 POL-09 — `tibyan.domain.contradictions` (دالة نقية، `apps/api/tibyan/domain/contradictions.py`)

- `find_contradictions(claims) -> list[ContradictionFinding]`: مسح أزواج قاعدي (`method="rule"`) بتقاطع (إجراء، فئة بيانات، نوع مستقبِل) + قطبية متعاكسة + شروط متوافقة (مساواة أو أحدهما `NONE`) + استثناء الصياغة الصريحة (نفي عام غير محدَّد النطاق + ادعاء منفصل محدَّد النطاق بغرض مذكور). خوارزمية حقلية هندسية مُعلَنة بالكامل (`doc/DECISIONS.md#D-ENG-B17-2`، لا نص تحليل حرفي يحدِّد الحقول).
- النوع (`type`) يُصنَّف قاعدياً لثلاثة من الستة فقط: `POLARITY` (نفس الوثيقة/اللغة)، `CROSS_DOC` (وثيقتان مختلفتان)، `CROSS_LANG` (لغتان مختلفتان). `SCOPE`/`PURPOSE`/`RETENTION` تحتاج حكماً دلالياً يتجاوز المقارنة الحقلية — غير مُصنَّفة هنا، مُسجَّلة صراحة (`doc/OPEN_QUESTIONS.md#62`).

### 2.3 POL-10 — `tibyan.domain.segmentation` (دالة نقية، `apps/api/tibyan/domain/segmentation.py`)

- `segment_document(text, headings, max_chars, overlap_chars) -> list[Segment]`: تقسيم بهرمية العناوين (أب/ابن/شقيق صحيح) ثم إعادة تجزئة أي قسم أطول من الحد عند حدود الجمل (`split_sentences`) مع تراكب.
- `split_sentences(text) -> list[(start, end)]`: فاصل الجمل العربي الحرفي (`. ؟ ! ؛ ۔` وسطر جديد) مع استثناء الترقيم القانوني (`"1."`/`"أ."`) — مُتحقَّق بخاصية إلزامية (الأطراف تغطي النص الأصلي بالضبط، بلا فجوة ولا تراكب).
- `DEFAULT_MAX_CHARS=4000`/`DEFAULT_OVERLAP_CHARS=200`: قيمتان ابتدائيتان متحفظتان، مُسجَّلتان صراحة كـ"يُعايَران لاحقاً" (`doc/ASSUMPTIONS.md#A33`)، تماماً كما تصفهما Analysis 4 §5.3(د) نفسها.
- **بلا أي نقطة استدعاء من worker حقيقي اليوم** — مُفصَح عنه صراحة (`doc/DECISIONS.md#D-ENG-B17-4`): لا سلسلة استخراج لحظي متعدد المقاطع موجودة بعد (تحتاج LLM حياً، لا يزال محجوباً).

### 2.4 الوصل الحقيقي بخط الأنابيب (`tibyan.worker.stages`)

- `run_extract_claims`: يحسب `vagueness_flags` حقيقية من `quote_text` عبر `detect_vagueness_flags` ويخزّنها في `core.claims.vagueness_flags` (كانت دائماً `{}` الافتراضي). يستدعي `_detect_and_insert_contradictions` (جديدة) بعد كل إدراج ادعاء — تستعلم **كل** ادعاءات المراجعة، تشغّل `find_contradictions`، وتكتب أي نتيجة في `core.contradictions`.
- `run_gate`: يقرأ `vagueness_flags` من صف الادعاء الحقيقي ويحسب `defeating_vagueness = is_defeating(...)` بدل `False` الثابت؛ يستعلم `core.contradictions` مباشرة لمعرفة إن كان الادعاء الحالي طرفاً في تناقض موثَّق ويحسب `internal_contradiction` بدل `False` الثابت.
- **درس مكتشَف أثناء الاختبار (`doc/LEARNINGS.md#58`):** `internal_contradiction` فعّال فقط على مسار الاتفاق (`_agreement`) وفئة C/D (`_non_observable`) — لا أثر له على مسار `_contradiction` نفسه (relation=CONTRADICTS)، تماماً كما ينص Analysis 5 §6.14 حرفياً ("تتقدّم سلسلة التناقض على غموض التناقض الداخلي"). أول اختبار قاعدة بيانات كُتب بافتراض خاطئ (relation=CONTRADICTS) فشل فعلياً، صُحِّح باستعمال relation=UNRELATED.

### 2.5 API وواجهة الويب

- `GET /audits/{id}/claims`: يعيد الآن `vagueness_flags` (قائمة `LabeledCode`) لكل ادعاء.
- `GET /audits/{id}/verdicts/{id}`: يعيد الآن `ambiguity_basis` (موجود في `core.verdicts` منذ B4 بلا مسار قراءة حتى اليوم) + `vagueness_flags` داخل `claim` المُضمَّن.
- واجهة الويب: `AmbiguityBasisList.tsx` (جديد، يظهر فقط حين `ambiguity_basis` غير فارغة — مطابق لقيد DB الحقيقي) + علامات أعلام الغموض على اقتباس كل حكم في `VerdictCard.tsx`. لا نقطة `/contradictions` عامة جديدة — القرار وسببه في `doc/DECISIONS.md#D-ENG-B17-5`.

## 3. ما لم يُبنَ عمداً (مُفصَح عنه، لا اختراعاً)

- `run_extract_claims` لا يزال الشريحة الرفيعة أحادية الادعاء من B8 (`doc/OPEN_QUESTIONS.md#44`) — فكاشف التناقضات الحقيقي (POL-09) يُنتج **صفر صفوف** على خط الأنابيب الفعلي اليوم (مُختبَر بقاعدة بيانات حقيقية بادعاءات مُدرَجة يدوياً فقط، `doc/DECISIONS.md#D-ENG-B17-3`).
- `tibyan.domain.segmentation` (POL-10) حقيقي ومُختبَر بالكامل لكن بلا مستهلك — نفس حجب LLM.
- أنواع التناقض `SCOPE`/`PURPOSE`/`RETENTION` غير مُصنَّفة قاعدياً.
- `V.GENERIC_TEMPLATE` بلا كاشف معجمي حقيقي.
- `confirm_model_flag` مكتوبة ومُختبَرة لكن بلا مستدعٍ حقيقي (لا استخراج LLM حي بعد).

## 4. الانحدار الكامل (كل رقم أُعيد تشغيله فعلياً اليوم)

```
uv run pytest -q -m "not live_llm" --basetemp=<explicit, Windows tmp_path permission workaround>
2432 passed, 3 deselected in ~98s   (كانت 2379+3 بعد B14، +53 اختباراً جديداً بالضبط:
                                      49 دالة نقية (test_domain_vagueness.py 13 +
                                        test_domain_contradictions.py 20 +
                                        test_domain_segmentation.py 16) +
                                      4 PostgreSQL حقيقية (test_pol_wiring_db.py))

uv run ruff check .            → All checks passed!
uv run mypy                    → Success: no issues found in 114 source files
uv run lint-imports              → Contracts: 7 kept, 0 broken.
python packages/schemas/codegen/generate.py --check   → OK: generated schema files are up to date.
tools/check_db_banned_columns.py <dsn 127.0.0.1:5433>  → OK: no score|rating|grade|risk column

npm run typecheck    → clean (كل مساحات العمل)
npm run lint         → clean (eslint --max-warnings=0)
npm run format:check  → All matched files use Prettier code style! (بعد prettier --write لملفين عدَّلتهما هذه الجلسة)
npx jscpd --config .jscpd.json → exit 0 (لا تكرار فوق العتبة)

npm test (apps/web)
  Test Files  9 passed (9)
  Tests  36 passed (36)   (كانت 33/33، +3: ambiguity_basis/vagueness_flags في VerdictCard.test.tsx)

npm test (apps/extension)
  Test Files 11 passed (11)
  Tests 66 passed (66)   (بلا تغيير — لم تُمس الإضافة هذه الجلسة إطلاقاً)
```

**ملاحظة بيئية مُسجَّلة، لا انحداراً حقيقياً (نفس فئة `D-ENG-B4-8`/B14):** تشغيل `uv run pytest` دون `--basetemp` صريح يُظهر أخطاء `PermissionError` على `pytest-of-<user>` المؤقت على Windows لملفات غير متعلقة بهذه الجلسة (`test_adapters_llm_doubles.py`, `lab/tests/test_generator.py`) — أُزيلت بالكامل بـ`--basetemp` صريح، العدد النهائي 2432+3 مطابق تماماً لحساب 2379+53.

## 5. التحقق المباشر بقاعدة بيانات حقيقية (`apps/api/tests/db/test_pol_wiring_db.py`)

أربعة اختبارات ضد PostgreSQL 16 حقيقي (`docker compose up -d postgres`، هجرات مُطبَّقة فعلياً، DSN بـ`127.0.0.1` لا `localhost` — `doc/LEARNINGS.md#55`):
1. ادعاء باقتباس يحمل `V.HEDGE`/`V.UNDEF_PARTNER` ضد `P.NO_ID_TO_RECIPIENT` → `run_gate` ينتج `ambiguous_disclosure` حقيقياً بـ`AB.VAGUE_WORDING` في `ambiguity_basis`.
2. نفس الصياغة الغامضة ضد `P.COOKIE_CATEGORY_DISCLOSED` (خارج نطاق محمولات الاتصال/المعرّفات) → الحكم يُحسم بعلاقة المطابقة وحدها (`consistent`)، لا يُبطَل بالغموض.
3. ادعاءان متناقضان حقيقيان (نفي عام + تأكيد متعارض، نفس الإجراء/الفئة) → `_detect_and_insert_contradictions` يكتب صفاً حقيقياً واحداً في `core.contradictions` (`type=POLARITY`, `method=rule`)، و`run_gate` للادعاء السالب يقرأ `internal_contradiction=True` من هذا الصف الحقيقي وينتج `ambiguous_disclosure` بـ`AB.INTERNAL_CONTRADICTION`.
4. ادعاء وحيد لمراجعة واحدة → `core.contradictions` يبقى فارغاً حقيقياً (إفصاح صادق عن حدود الشريحة الرفيعة، لا سلوكاً وهمياً).

## 6. فحص أمني (I6/I7/I12) على الفرق الفعلي

- **I6 (لا score/rating/grade/risk):** `grep` نصي مباشر على كل الملفات الجديدة/المعدَّلة (صفر تطابق خارج تعليقات تشرح القاعدة نفسها، موروثة من قبل هذه الجلسة) + `test_public_api_openapi.py::test_no_score_field_anywhere` يمر على المخطط الحي بعد إضافة `vagueness_flags`/`ambiguity_basis`. `tools/check_db_banned_columns.py` نظيف على قاعدة بيانات حقيقية.
- **I12 (لا عبارات ممنوعة):** `tools/check_banned_phrases.py` شُغِّل فعلياً على كل ملفات الدومين/الـAPI/المواصفة الجديدة (`vagueness.py`, `contradictions.py`, `segmentation.py`, `stages.py`, `schemas.py`, `routes_audits.py`, `doc/spec/vagueness-relevance.md`) — نظيف. (ملاحظة منهجية: الفحص نفسه يُشغَّل في CI فقط ضد ملفات ثابتة محدَّدة — `doc/spec/banned-phrases.md` وملفات الفحص — لا ضد `doc/*.md` السردية التي تذكر العبارات الممنوعة *كنص مقتبَس* لشرح القاعدة نفسها، وهذا هو التمييز الصحيح؛ تحقَّقتُ يدوياً أن كل مطابقة من هذا النوع في `doc/DECISIONS.md`/`doc/LEARNINGS.md` موجودة مسبقاً من جلسات سابقة، لا من هذه الجلسة).
- **I17 (قواميس مغلقة):** `VAGUENESS_CODES`/`CONTRADICTION_TYPES` تعيدان تعريف المفردتين المغلقتين حرفياً من `vagueness-codes.schema.json`/`core.contradictions.type` CHECK — لا كود مُخترَع، مُختبَر صراحة (`test_connection_identifier_predicates_is_restricted_to_named_five`, `test_contradiction_finding_rejects_unknown_type`).
- **grep أسرار:** لا مسار كود جديد هذه الجلسة يقرأ أي متغيّر بيئة لمفتاح LLM (B17 لا تلمس طبقة الذكاء الاصطناعي الفعلية، الكاشفان معجميان/قاعديان بحتان).

## 7. اعتمادية جديدة؟ هجرة جديدة؟

لا لكليهما. لا حزمة npm/pip جديدة. لا migration جديدة — `core.claims.vagueness_flags` و`core.contradictions` موجودان منذ B2 بأعمدة/قيود كافية بالكامل لما بُني هنا.

## 8. ملخص الحالة بعد B17

POL-08/POL-09 حقيقيان وموصولان فعلياً بخط الأنابيب (`run_extract_claims`/`run_gate`) والـAPI والواجهة — `ambiguous_disclosure` أصبح الآن يحمل سبباً حقيقياً (`ambiguity_basis`) للمرة الأولى عبر REST/الويب. POL-10 حقيقي ومُختبَر لكن بلا مستهلك (محجوب بنفس نفاد LLM). فجوة حقيقية واحدة غير معطِّلة: التناقضات تُكتشف فعلياً فقط حين يوجد أكثر من ادعاء واحد لكل مراجعة، وهذا لا يحدث بعد في الشريحة الرفيعة الحالية — مُختبَر بمعزل بقاعدة بيانات حقيقية، لا بمحاكاة. صفر انحدار (2432 يمر + 3 مُتخطّاة، web 36/36، extension 66/66). **التوصية التالية (من `doc/phases/R2-SCOPE.md` حرفياً، المرحلتان الوحيدتان غير المحجوبتين اليوم):** **B23** (مختبر R2 + التشغيل/الأمان، مستقل تماماً) أو **B16** (الطبقة التنظيمية الكاملة، يحتاج عملاً فعلياً أولاً لجلب نصوص `legal_refs` لا قرار مالك معلَّقاً).
