# تقرير المرحلة B6 — المختبر (Lab Mode)

**التاريخ:** 2026-11-19. **الحالة:** ◐ منجزة جزئياً ومتحقَّقة محلياً فعلياً — راجع `doc/PLAN.md#B6` للفجوات الصريحة الثلاث المتبقية.

## 1. ما طُلب، وما الذي كان متاحاً فعلياً قبل البدء

`doc/PLAN.md#B6` (قبل هذه الجلسة) ينص على: مولّد مواقع معلَّم، سيناريوهان لـR1 (ثم الثمانية الباقية في R2) مع Ground Truth فعلي، وLab Mode (قائمة سماح `*.lab`). تعليمات هذه الجلسة وسَّعت هذا النطاق صراحة لتشمل: الثمانية كاملة الآن (لا الاثنين فقط)، وحالات حدّية لـI4/I13/I16/I5 (EX-1 جزئي)، وحسم (أو توثيق فتح) Q2.

**إعادة التحقق المطلوبة من `doc/spec/lab-and-benchmark.md` تمت فعلياً** (لا اعتماداً على ملخص سابق): قراءة مباشرة لـ`Analysis/Preliminary analysis.txt` §13، `Analysis/New Text Document.txt` §8/9، و`Analysis/Detailed Analysis 1.txt` (جدول LAB-01..07)، و`Analysis/Detailed Analysis 5.txt` §6.15.3 (اكتُشف هنا تحديداً — انظر §2 أدناه). النتيجة: المسودة توصيف دقيق لغياب تصميم برمجي فعلي للمولّد وأداة الوسم، **لكنها أخطأت في وصف واحد محدَّد**: زعمت "لم تُكتب محتويات أي سيناريو فعلياً بعد" بينما §6.15.3 يحمل فعلاً جدولاً حرفياً يربط كل سيناريو برقمه بحكمه المتوقَّع (ثمانية صفوف) — مُسجَّل في `doc/OPEN_QUESTIONS.md#31`.

## 2. الاكتشاف الحاسم: Analysis 5 §6.15.3 يحمل أحكاماً متوقَّعة حرفية للثمانية

جدول "مطابقة سيناريوهات المختبر الثمانية" يربط كل سيناريو برقمه بحكمه:

| # | السيناريو | الحكم المتوقَّع (حرفياً من §6.15.3) |
|---|---|---|
| 1 | يحترم الرفض | `consistent` |
| 2 | يرسل معرّفاً قبل الموافقة | `direct_contradiction` |
| 3 | يستمر بعد الرفض | `direct_contradiction` (+ حالة الاستثناء البعيد §6.14ب) |
| 4 | المتتبعات بعد القبول فقط | `consistent` |
| 5 | جهة غير مفصح عنها | `missing_disclosure` (عكسي) |
| 6 | تناقضات داخلية | `ambiguous_disclosure` |
| 7 | كيان غير معروف | `insufficient_evidence` |
| 8 | يتوقف بعد السحب (R3) | `consistent` (مثالياً — انظر §5 أدناه) |

هذا الجدول هو **الأساس الحقيقي** لكل ما بُني في هذه الجلسة — لا اختراعاً جديداً. الجدول لا يحمل `potential_inconsistency` لأي سيناريو من الثمانية؛ §6.14ب ("مصفوفة الحالات الحدّية") يوفّر الأساس الحرفي لتغطيته عبر متغيّر «الاستثناء البعيد» داخل السيناريو 3 نفسه (بدل اختراع سيناريو تاسع منفصل).

## 3. ما بُني فعلياً

- **`lab/tibyan_lab/`** حزمة `uv` جديدة كاملة (مُسجَّلة في `pyproject.toml`/`.importlinter`/`mypy`/`ruff`، تعتمد على `tibyan-api`/`tibyan-schemas` عبر مصادر الـworkspace).
  - `capability.py` — `TIBYAN_LAB_MODE_ENABLED` (معطَّل افتراضياً لأي قيمة غير صريحة)، `is_lab_host`/`require_lab_mode`/`require_lab_target`.
  - `taxonomy_version.py`/`predicate_specs.py` — إعادة تصدير مباشرة (DRY) من `tibyan.adapters.db.taxonomy_seed` (`NORMALIZED_VERSION="1.2"`, `PREDICATE_SPECS`).
  - `site_config.py` — `SiteConfig`/`CmpStyle`/`PolicyVariant` (معاملات توليد محض، ليست تصنيفاً مغلقاً I17)، مع تحقق صارم أن كل `third_party_domains` من `*.lab` حصراً.
  - `generator.py` — يكتب `index.html`/`privacy-policy.html`/`ground_truth.json` حقيقية إلى القرص؛ كل اقتباس ادعاء يُتحقَّق حرفياً من وجوده في الصفحة المولَّدة قبل إرجاع النتيجة (فحص ذاتي، لا افتراض).
  - `reducers.py`/`predicate_specs.py` — جداول §6.5.1/§6.5.4 المطبَّقة يدوياً لتحويل `Phenomenon` إلى تجميعات `FwdFacts`.
  - `scenario.py`/`harness.py` — الأنواع المشتركة والهرنس الذي يُشغِّل كل ادعاء ضد `tibyan.domain.gates.decide_forward`/`decide_reverse` و`tibyan.domain.predicates.evaluate_predicate` و`tibyan.domain.limitations.derive_limitations` **الحقيقية غير المعدَّلة**.
  - `scenarios/s1..s8` + `edge_cases.py` + `registry.py` — 14 ادعاءً إجمالياً (تفصيل في `doc/PLAN.md#B6`).
- **إفصاح المسار (مطلوب صراحة):** `apps/scanner` لا يزال Stub (`tibyan_scanner/stub.py`، بلا أي قدرة التقاط). **لا تكامل ماسح حقيقي في هذه الجلسة.** الحقائق السلوكية (`Phenomenon`) مُركَّبة يدوياً في كل ملف سيناريو، ومُعلَّمة بذلك صراحة في docstring كل ملف وفي `harness.py` نفسه. الجزء **الحقيقي وغير المُحاكى** من المسار هو كل ما يلي تلك النقطة: `evaluate_predicate` → `decide_forward`/`decide_reverse` → `derive_limitations`، بلا أي استبدال/Mock لمنطق القرار.
- **عزل Lab Mode بنيوياً:** عقد `.importlinter` جديد `production-never-imports-lab` (يمنع `tibyan`/`tibyan_scanner`/`tibyan_renderer` من استيراد `tibyan_lab` إطلاقاً) + اختبار نصي مباشر مستقل (`lab/tests/test_production_isolation.py`) لا يعتمد على تشغيل `lint-imports` ليعمل.

## 4. نتائج التحقق الفعلية

```
uv sync --all-packages                 → نجح، بنى وثبَّت tibyan-lab فعلياً
uv run ruff check .                    → All checks passed!
uv run mypy                            → Success: no issues found in 59 source files
uv run lint-imports                    → Contracts: 6 kept, 0 broken (production-never-imports-lab من ضمنها)
uv run pytest -q                       → 2204 passed, 3 skipped (live_llm)
uv run pytest -q lab/tests             → 120 passed (البطارية الكاملة ضد tibyan.domain الحقيقي)
```

**صفر Mock لمنطق البوابة نفسه.** جميع الـ120 اختباراً تستهلك `tibyan.domain.gates`/`predicates`/`verifiability`/`limitations` الحقيقية غير المعدَّلة في هذه الجلسة (تأكَّد بقراءة الملفات الأربعة قبل البدء، لا بافتراض).

**ملاحظة بيئة صادقة:** عدد الاختبارات الإجمالي قبل B6 (2084 حسب `doc/STATE.md` بعد B5) + 120 جديدة من B6 = 2204 بالضبط — تطابق مباشر، فلا انجراف. (فرق طفيف لاحظته هذه الجلسة بين عدّي الأولي لاختبارات `apps/api`/`packages/*` خارج `lab/` [2087] وعدّ B5 المُعلَن [2084] يعود على الأرجح لاختلاف توفر Docker/Testcontainers بين جلستين مختلفتين لاختبارات `apps/api/tests/db/`، لا لتعديل في هذه الجلسة — لم تُعدَّل أي من تلك الاختبارات).

**فخ بيئة تنفيذ حقيقي اكتُشف وأُصلح أثناء هذه الجلسة:** `uv sync`/`uv run` بلا `--all-packages` لا يثبِّتان أعضاء الـworkspace إطلاقاً هنا (المشروع الجذري `dependencies=[]`)؛ الإصلاح: استعمال `--all-packages` كما يفعل `.github/workflows/ci.yml` بالفعل. تفصيل كامل في `doc/LEARNINGS.md#29`. كذلك `html.escape()` الافتراضي (`quote=True`) كسر تطابقاً حرفياً لنص اقتباس يحتوي علامتي تنصيص متداخلتين — مُصحَّح بـ`quote=False` لمحتوى العنصر (`doc/LEARNINGS.md#30`).

## 5. ما لم يكتمل عمداً (لا اختراعاً، توثيقاً صريحاً)

1. **EX-1 الكامل** (§6.15.1، مئات الآلاف من التركيبات) — أربع حالات حادة مباشرة فقط لـI4/I13(×2)/I16 بدل الشبكة التوافقية الكاملة. `doc/DECISIONS.md#D-ENG-B6-3`، `doc/OPEN_QUESTIONS.md#29`.
2. **السيناريو الثامن (`P.STOPS_AFTER_WITHDRAW`)** — الحكم المثالي `consistent` (معلَّم "R3" في النص المصدر نفسه) غير قابل للبناء بلا اختراع صف `ref.predicate_specs` غير محسوم (`#14`). الحقيقة المرجعية الصادقة الوحيدة اليوم: رفض `PredicateNotSpecifiedError` صريح، مُختبَر فعلياً. `doc/DECISIONS.md#D-ENG-B6-4`.
3. **تكامل ماسح حقيقي** — لا ماسح حقيقي بعد (B7)؛ المسار المُختبَر فعلياً يبدأ من حقائق سلوكية مُركَّبة يدوياً، لا من التقاط حقيقي.

## 6. Q2 (`doc/OPEN_QUESTIONS.md#25`) — لم يُحسَم

قسم المعيار/المختبر نفسه (Analysis 5 §13 وAnalysis 5 §6.15 بالكامل) **لا يذكر Q2 إطلاقاً** — لا غطاء هناك يحسمها كما طلبت هذه المهمة البحث عنه تحديداً. إعادة قراءة §6.3.3 (مصدرها الأصلي) أثناء هذه الجلسة أظهرت نصاً حرفياً (`LlmResult{proposed_ceiling:Ceiling|None}`, `llm_ceiling=min(run1,run2)`) أقرب لمقارنة *حرفية* بين قيمتَي سقف من تشغيلتين، بينما تفسير B5 الفعلي (`LLMClient._combine_runs`) قاعدة *اتفاق* على `relation` بدل ذلك — تباين حقيقي مُسجَّل (`doc/DECISIONS.md#D-ENG-B6-5`)، لكن **لم تُعدَّل شيفرة B5** (خارج نطاق B6)، وتبقى مفتوحة بانتظار قرار المالك.

## 7. الترخيص

كل نصوص السياسات/الادعاءات المولَّدة مكتوبة أصلاً لهذه الجلسة (لا نسخ من أي مرجع). `doc/licenses.md` يُصرِّح باستلهام مفهومي فقط من PolicyGapper ("Gap Detection")، لا نصه ولا بياناته (`Dataset/` ممنوع كلياً أصلاً) — لم يُستعمل أي منهما هنا إطلاقاً.

## 8. التوصية لـB7

B7 (الماسح وegress-guard والبروتوكول) هو الخطوة الطبيعية التالية: بناء التقاط حقيقي (Playwright) يُنتج فعلياً `Phenomenon`-مكافئات من مواقع `*.lab` هذه الجلسة (حماية SSRF يجب أن تسمح صراحة بـ`*.lab` فقط عبر `tibyan_lab.capability.require_lab_target`، لا فتح عام)، مما يسمح لاحقاً باستبدال الحقائق المُركَّبة يدوياً هنا بالتقاط حقيقي كامل لنفس السيناريوهات الثمانية دون تغيير الهرنس أو الحقيقة المرجعية نفسها.
