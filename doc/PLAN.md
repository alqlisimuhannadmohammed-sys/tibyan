# PLAN.md — الخطة التنفيذية المفصَّلة (القسم 8.1 من البرومبت الرئيسي)

رمز الحالة: ☐ لم يبدأ · ◐ جارٍ · ☑ مكتمل ومتحقَّق. كل مرحلة ترتبط بتبعياتها، ولا تُغلَق إلا باجتياز تعريف إنجازها (معايير AC موثَّقة فعلياً من ملفات التحليل حيث وُجدت، ومُعلَّمة `[مسودة]` حيث لم توجد).

---

## B0 — الجرد والاستيعاب والتراخيص والخطة ◐ (هذه الجلسة؛ ينتظر موافقتك ليُغلَق)
**المهام:**
1. ☑ قراءة كل ملفات `Analysis/*.txt` الثمانية كاملة.
2. ☑ قراءة `tools.txt.txt` ونقل المفاتيح إلى `.env`/`.env.example`، وتحديث `.gitignore`.
3. ☑ جرد وتصنيف تراخيص 13 أرشيف مرجعي (`doc/licenses.md`) وكتابة `doc/references/<name>.md` لكل منها + `MAPPING.md`/`INDEX.md`.
4. ☑ جرد المصادر القانونية (`doc/legal/sources.md`, `leads.md`, `unfair-terms-catalog.md`) ومحاولتا جلب آلي فعليتان (فشلتا، موثَّق بصدق).
5. ☑ كتابة `doc/00-inventory.md`, `01-understanding.md`, `INVARIANTS.md`, `ARCHITECTURE.md`, `TESTING.md`, `DECISIONS.md`, `ASSUMPTIONS.md`, `OPEN_QUESTIONS.md`, `VERIFIED_FACTS.md`, `LEARNINGS.md`, `CHANGELOG.md`, `STATE.md`.
6. ☑ مسودتا مواصفة للمرحلتين الغائبتين 9 و10 (`doc/spec/security-ops.md`, `doc/spec/lab-and-benchmark.md`) + `doc/spec/gates.md` (تجميع، موجود فعلاً) + `doc/spec/banned-phrases.md` (مسودة).
7. ☑ `CLAUDE.md` في الجذر.
8. ☐ **عرض ملخص الفهم والفجوات والأسئلة عليك، وانتظار موافقتك الصريحة** — نقطة التوقف الإلزامية الوحيدة قبل البدء (§8.1.2).

**تعريف الإنجاز:** وثائق القسمين 2 و7 مكتملة (✓)، وموافقتك على هذه الخطة (⏳ بانتظارها).

---

## B1 — الأساس الهندسي ◐ (هذه الجلسة؛ فجوة واحدة متبقية: تنفيذ CI الفعلي على GitHub — لا remote بعد)
**التبعية:** موافقتك على B0 (D-OWNER-4). ✅
**المهام:**
- ☑ `git init` + 4 إيداعات منطقية (ذاكرة المشروع، سقالة Python، أدوات TS، Docker/CI/ماسحات).
- ☑ هيكل monorepo: `apps/{api,web,extension,scanner,renderer}`, `packages/{schemas,tibyan-common}`, `lab/`, `benchmark/`, `data/{registry,legal}`, `tools/`. طبقات `apps/api/tibyan/` الثمانية كاملة.
- ☑ أدوات الجودة: `ruff` (نظيف)، `mypy --strict` على `domain` (+ بقية الطبقات غير صارمة بعد، نظيف 17 ملف)، TypeScript `strict` (3/3 حزم)، `import-linter` (5 عقود، أُثبتت بكسر متعمَّد)، `jscpd` (أُثبت بملف تكرار مؤقت).
- ◐ `gitleaks`: إعداد (`.gitleaks.toml`) موجود ومُدرَج في CI، **لكن لم يُشغَّل محلياً فعلياً** (لا ثنائي متاح في هذه البيئة) — تحقق بديل يدوي عبر `git log -p --all | grep` على المفاتيح الحقيقية (صفر تطابق).
- ◐ Docker Compose: PostgreSQL 16 حقيقي + stubs لـ`api`/`worker`/`web`. **التحقق النحوي فقط** (`docker compose config`)؛ `docker compose build/up` لم يُختبر (Docker daemon غير متاح في بيئة التنفيذ). تخزين ملفات (MinIO) مؤجَّل لـB3+ (لا حاجة فعلية في B1 بلا بيانات).
- ◐ CI: `.github/workflows/ci.yml` مكتوب بعشر بوابات، وكل بوابة أُثبتت محلياً (مباشرة أو بمحاكاة الأمر الذي ستشغّله GitHub Actions) **لكن لم يُشغَّل على GitHub فعلياً** — لا remote git بعد (فجوة مُسجَّلة، ليست قراراً).
- ☐ إعدادات `pydantic-settings`، وسجلات مهيكلة — **مؤجَّلة عمداً لـB3/B9** (لا قيمة حقيقية بلا اتصال قاعدة بيانات/FastAPI فعلي؛ تفادي بناء سقالة إضافية B1 لن تُستعمل فوراً).
**تعريف الإنجاز:** ◐ كل بوابة محلية تعمل وتفشل فعلياً عند خرقها المتعمَّد (مُثبَت لـ import-linter/schemas-freshness/banned-phrases/jscpd). **لم يتحقق بعد:** "CI أخضر على GitHub" حرفياً (لا remote)، و`gitleaks` الفعلي، وبناء Docker الفعلي. التفاصيل الكاملة في `doc/phases/B1-report.md`.

---

## B2 — المواصفات والعقود ☑ (هذه الجلسة؛ مغلقة بالكامل محلياً)
**التبعية:** B1. ✅
**المهام:**
- ☑ `packages/schemas`: مصدر وحيد للتصنيف (I17) — **29 ملف تعداد مغلق** تحت `src/schema/taxonomy/`، كل واحد موسوم بمصدره ومُزوَّد بـ`label_ar`/`label_en` (`x_taxonomy.terms`، جاهز لبذر `ref.taxonomy_terms` في B3؛ بذور SQL نفسها مؤجَّلة لـB3 عمداً كما تنص هذه الخطة).
- ☑ JSON Schemas: `claim.schema.json` (v1 الكامل من Analysis 2 §3.4.1، مع تسويتين مسجَّلتين `doc/DECISIONS.md#D-ENG-B2-2/3`)، `event.schema.json` (Analysis 2 §3.5.2)، `entity.schema.json` (§3.6.3)، `capture-bundle.schema.json`، `manifest.schema.json` (I10، حقول Analysis 4 §5.9هـ الملزمة).
- ☑ `verdict.schema.json` أُعيد توظيفه من الأحكام الستة (B1) إلى سجل `core.verdicts` الكامل بعد C1-C12؛ الأحكام الستة صارت `taxonomy/verdict-kind.schema.json`.
- ☑ `codegen/generate.py` مُمدَّد فعلياً لمخططات كائنية كاملة (كائنات متداخلة، مصفوفات، `$ref` بين الملفات، Pydantic v2 + TS)، مع إثبات `--check` فعلي (تلاعب→فشل→تصحيح→نجاح) على المجموعة الكاملة.
- ☑ test-vectors المشتركة: `packages/schemas/testvectors/` (12 متجهة عربية واقعية)، مُتحقَّقة مرتين (JSON Schema خام + Pydantic) في `packages/schemas/tests/test_testvectors.py`.
- ☐ **مواصفة الترميز القانوني النهائية** (`docs/spec/canonical-hash.md` المذكورة في Analysis 4 §5.9أ) — لم تُكتب في هذه الجلسة؛ ليست من مخرجات JSON Schema مباشرة، تُنقل لـB3 (الهجرات نفسها تحتاجها لدوال `row_hash`).
- ☐ **`doc/spec/banned-phrases.md` النهائي** — لم يُراجَع/يُعتمَد نهائياً في B2 الفعلي؛ ما زال مسودة B0 (بند صريح متبقٍّ، ينتظر مراجعتك).
- ☐ **جداول إسناد المحمولات (`ref.predicate_specs`، من تصحيح C4)** — قرار B1 كان تأجيل هذا لأنه جدول SQL (بذور/هجرة)، لا JSON Schema؛ تُبنى فعلياً في B3 كجزء من هجرة 0001 (`ref.predicate_specs(predicate_id, required_level, states_rule, allowed_classes)`)، لكن قاموس `testable-predicates` (قائمة المعرِّفات نفسها) موجود فعلاً في `packages/schemas/src/schema/taxonomy/testable-predicates.schema.json`.
**تعريف الإنجاز (AC موثَّقة):** ☑ التوليد الآلي يعمل ويفشل CI عند الانحراف (مُثبَت فعلياً)، ومتجهات الاختبار تمر (67 اختبار pytest + فحوصات TS). تفاصيل التحقق الكاملة في `doc/phases/B2-report.md`.

---

## B3 — قاعدة البيانات ☑ (2026-11-19، منجزة ومتحقَّقة على PostgreSQL 16 حقيقي)
**التبعية:** B2. ✅
**المهام المُنجزة:**
- ☑ الهجرات 0001–0007 (SQL يدوي بالكامل، `apps/api/migrations/`) للمخططات الأربعة `ref/core/evid/ops` **مع تصحيحات C1–C12 مطبَّقة مباشرة من البداية** (صيغة Analysis 5 §6.13 النهائية، لا §5.14 الوسيطة — `doc/DECISIONS.md#D-ENG-B3-2`).
- ☑ الأدوار (`tibyan_owner/api/worker/readonly`) وTriggers (`forbid_mutation`, `guard_insert`×2, `guard_input_action`, `verify_claim_quote`, `append_ledger`, `seal_evidence`, `verify_chain`, حماية `core.audits`, `purge_audit`).
- ☑ قيود CHECK: `i1_direct`, `potential_gate`, `consistent_gate` (C8، جديد بالكامل)، `missing_gate`، `reverse_kinds`/`ambiguous_basis`/`insufficient_reason` (C9/C10) — كاملة بتصحيحات C7–C12.
- ☑ بذر `ref.taxonomy_terms`/`ref.entity_categories`/`ref.category_recipient_map`/`ref.predicate_specs` آلياً من 30 ملف JSON (`apps/api/tibyan/adapters/db/taxonomy_seed.py`).
- ☑ الترميز القانوني (`doc/spec/canonical-hash.md` + `canonical_hash.py`، كان مؤجَّلاً من B2).
- ☑ حسم `doc/OPEN_QUESTIONS.md#11` بالكامل (`banner_outcome`/`charset_class`/`identifier_findings.detection`).
**تعريف الإنجاز (AC-4.1–AC-4.4 وAC-4.11):** ☑ **متحقَّق فعلياً** — 55 اختبار تكامل على PostgreSQL 16 حقيقي (مثيل منفصل تحت سيطرتنا؛ Docker Desktop تعطَّل فعلياً في بيئة التنفيذ، تشخيص كامل بصدق في `doc/phases/B3-report.md#2.1`)، حالات NULL مختبَرة صراحة لكل شرط بولياني في `i1_direct` (فخ `CHECK`)، وفشل تلاعب السلسلة مُختبَر فعلياً (`test_i9_tamper_is_detected`). التفاصيل الكاملة في `doc/phases/B3-report.md`.

---

## B4 — `domain` النقي ☑ (2026-11-19، منجزة ومتحقَّقة محلياً)
**التبعية:** B3. ✅ (قيود `core.verdicts` الآن أرض صلبة حقيقية يُقاس عليها — `doc/phases/B3-report.md#5`).
**المهام المُنجزة:**
- ☑ التطبيع العربي N1–N7 مع خريطة الإزاحة (`apps/api/tibyan/domain/normalize.py`) + اختبار خاصية (بديل `hypothesis` غير المتوفر: شبكة أحرف عربية شاملة + تعمية عشوائية مبذورة).
- ☑ تصنيف فئة القابلية للتحقق A/B/C/D + قاعدة V0 الحتمية (`verifiability.py`).
- ☑ مُخصِّص المحمولات الأربعة المبذورة فعلياً، مع رفض صريح للستة الباقية (`predicates.py`، `doc/OPEN_QUESTIONS.md#14`).
- ☑ البوابات الكاملة (`decide_forward`/`decide_reverse`) نسخاً حرفياً من Analysis 5 §6.6/§6.8 مع C1-C12، واشتقاق الحدود الإلزامي (`gates.py`/`limitations.py`).
- ☐ **الإنتروبيا:** قرار صريح بعدم البناء في `domain/` (تنتمي لـ`packages/tibyan-common`، لا مستدعٍ فعلي بعد E4 — `doc/DECISIONS.md#D-ENG-B4-6`).
- ☐ **التجزئة القانونية:** مبنية فعلياً في B3، لا تكرار هنا (DRY).
**تعريف الإنجاز (AC-5.x وAC-6.x):** ☑ اختبارات خصائص (جداول/شبكات استقصاء شاملة بديلة عن `hypothesis`): رتابة البوابات (PT-2)، "النموذج لا يرفع الحكم أبداً" (PT-4)، فئة C/D لا تصل Direct/Potential/Consistent (PT-8، I13)، جهة دون `documented` لا تصل Direct/Potential (PT-9، I4). تطابق ناتج البوابة مع قيود قاعدة البيانات الحقيقية: `apps/api/tests/db/test_gate_db_roundtrip.py` (تفاصيل كاملة في `doc/phases/B4-report.md`).

---

## B5 — محوّل LLM ◐ (2026-11-19، طبقة المحوّل/السقوط التلقائي منجزة ومتحقَّقة؛ `llm_probe`/`provider_profile.json` لا تزالان مفتوحتين)
**التبعية:** B4 (منطقياً مستقل جزئياً، يمكن التوازي مع B4 المتأخرة).
**المهام:**
- ☑ `LLMProvider` (`apps/api/tibyan/ports/llm.py`، `Protocol`) + `LLMClient` (`apps/api/tibyan/adapters/llm/client.py`: كاش يُتجاوَز عمداً عند `Ceiling.DIRECT` تطبيقاً لـQ2، إعادة محاولة محدودة على الفشل العابر فقط، تحقق Pydantic في `base.py`، دفاع حقن موجّهات في `prompting.py`).
- ☑ `FakeLLMProvider` و`ReplayLLMProvider` (`apps/api/tibyan/adapters/llm/{fake,replay}.py`) — بلا اتصال شبكي، وهما ما تستعمله كل الاختبارات الآلية الملتزمة.
- ☑ **محرك الواجهة الحقيقي** لثلاثة مزوّدين فعليين من `.env` (`gemini.py`/`deepseek.py`/`grok.py`، شكل REST الحالي الحقيقي لكل منهم محقَّق حياً `doc/DECISIONS.md#D-ENG-B5-6`): Gemini (أساسي) ← DeepSeek (احتياطي أول) ← Grok/xAI (احتياطي ثانٍ)، سلسلة `FallbackLLMClient`/`config.py` ديناميكية بالكامل من `.env` (إضافة مزوّد رابع = سطر تسجيل واحد + سطر `.env`، بلا لمس مستدعٍ — مُثبَت فعلياً باختبار).
- ☐ أداة `llm_probe` (AI-06): 30–50 مثالاً عربياً/إنجليزياً فعلياً، قياس صحة المخطط والاقتباسات والثبات. **لم تُبنَ بعد** (`doc/OPEN_QUESTIONS.md#26`) — فحص حي محدود (مكالمة واحدة لكل مزوّد) نُفِّذ كاختبار يدوي اختياري فقط (`pytest -m live_llm`)، وكشف أن المزوّدين الثلاثة جميعاً بلا رصيد/حصة فعلية حالياً (`doc/OPEN_QUESTIONS.md#27`).
**تعريف الإنجاز:** ☑ AC-4.9's الشطر الأول (عقد `LLMProvider` على Fake/Replay، + إثبات بنيوي وسلوكي أن "النموذج لا يرفع حكماً أبداً" — `doc/DECISIONS.md#D-ENG-B5-1/2`، اختبارات `test_ports_llm.py`/`test_adapters_llm_client.py`). ☐ الشطر الثاني (نتيجة `llm_probe` فعلية في `provider_profile.json`) **لا يزال مفتوحاً** — يحتاج مفاتيح فعّالة الرصيد (`doc/OPEN_QUESTIONS.md#27`) قبل أن يُقاس بأرقام حقيقية لا مُعلَنة مسبقاً (§6.4).

---

## B6 — المختبر ◐ (2026-11-19، منجزة جزئياً ومتحقَّقة محلياً؛ ثلاث فجوات صريحة متبقية)
**التبعية:** B2 (المخططات). ✅ لم يُنتظَر موافقة صريحة منفصلة على `doc/spec/lab-and-benchmark.md` (استُعملت كمسودة عمل فقط كما نص B0 نفسه، وكل انحراف عنها مُسجَّل في `doc/DECISIONS.md#D-ENG-B6-1/2`)؛ **تجاوزت هذه الجلسة تسلسل R1(2)→R2(الباقي) الموصى به في `doc/PLAN.md`/Analysis 1 LAB-02 بتعليمات صريحة من المالك/الجلسة** (بناء الثمانية كاملة + EX-1 جزئي الآن، لا الاكتفاء بسيناريوهين).
**المهام المُنجزة:**
- ☑ `lab/tibyan_lab/` حزمة `uv` فعلية جديدة (`tibyan-lab`، مُضافة لـ`pyproject.toml`/`.importlinter`/`mypy`/`ruff`)، مولّد مواقع ثابتة حقيقية (`generator.py`: HTML+سياسة مكتوبة أصلاً، لا نسخ من أي مرجع مرخَّص) تحترم قائمة سماح `*.lab` (`LAB-03`) بتحقق مزدوج.
- ☑ ثمانية سيناريوهات (`scenarios/s1..s8`) مطابقة حرفياً لجدول Analysis 5 §6.15.3 (الحكم المتوقَّع لكل رقم)، زائد متغيّر «استثناء بعيد» داخل السيناريو 3 (§6.14ب) يغطي `potential_inconsistency` (الحكم السادس الغائب عن الجدول الأصلي) + أربع حالات حدّية إضافية (`edge_cases_invariants`: I4/I13×2/I16) — 14 ادعاءً إجمالاً، كلها حقيقة مرجعية مبنيّة هندسياً لا مُستنتَجة.
- ☑ الهرنس (`harness.py`) يُشغِّل كل ادعاء عبر `tibyan.domain.predicates.evaluate_predicate` ثم `tibyan.domain.gates.decide_forward`/`decide_reverse`/`tibyan.domain.limitations.derive_limitations` الحقيقية غير المعدَّلة — **لا محاكاة لمنطق القرار** في أي مكان؛ الحقائق السلوكية (`Phenomenon`) وحدها مُركَّبة يدوياً (`apps/scanner` لا يزال Stub بلا قدرة التقاط، B7)، مُفصَح عنه صراحة في كل ملف.
- ☑ مانيفست `ground_truth.json` آلي لكل موقع (`to_manifest_dict`)، يحمل `taxonomy_version="1.2"` (معاد تصديره من `tibyan.adapters.db.taxonomy_seed.NORMALIZED_VERSION`، DRY) و`lab_scenarios_version`.
- ☑ `TIBYAN_LAB_MODE_ENABLED` (`capability.py`): معطَّل افتراضياً (مُختبَر لكل قيمة غير صريحة)، + عقد `.importlinter` جديد (`production-never-imports-lab`) + فحص نصي مباشر في `pytest` (`test_production_isolation.py`) — عزل مزدوج بنيوي، لا توثيقي فقط.
- ☑ 120 اختباراً جديداً (`lab/tests/`)، كلها تمر فعلياً ضد البوابة الحقيقية (لا Stub)؛ `uv run pytest -q` الكامل: **2204 يمر + 3 مُتخطّاة عمداً** (كان 2084 بعد B5 بهذا العدّ نفسه؛ الفارق المتبقي عن B5 غير المرتبط بـ B6 راجع لاختلاف بيئة التنفيذ تجاه اختبارات `apps/api/tests/db/` حسب توفر Docker، لا انجرافاً من هذه الجلسة). `ruff`/`mypy`/`import-linter` نظيفة بالكامل.
- ☐ **EX-1 الكامل (الشبكة التوافقية بمئات الآلاف من التركيبات، §6.15.1):** غير مبني؛ أربع حالات حادة مباشرة فقط (`doc/DECISIONS.md#D-ENG-B6-3`، `doc/OPEN_QUESTIONS.md#29`).
- ☐ **السيناريو الثامن (`P.STOPS_AFTER_WITHDRAW`) غير مكتمل:** الحكم المثالي `consistent` غير قابل للبناء بلا اختراع صف `ref.predicate_specs` (موروثة من #14)؛ الحقيقة المرجعية الصادقة الوحيدة اليوم رفض صريح (`doc/DECISIONS.md#D-ENG-B6-4`، `doc/OPEN_QUESTIONS.md#30`).
- ☐ **تكامل ماسح حقيقي:** لم يُختبر (لا ماسح حقيقي بعد، B7)؛ المسار الحقيقي الوحيد المُشغَّل هو `evaluate_predicate`→`decide_forward`/`decide_reverse`، لا التقاط فعلي.
- ☐ **Q2 (`doc/OPEN_QUESTIONS.md#25`) لم يُحسَم** — قسم المعيار نفسه لا يذكره؛ تباين حرفي/تنفيذي حقيقي اكتُشف ومُسجَّل (`doc/DECISIONS.md#D-ENG-B6-5`) دون تعديل شيفرة B5.
**تعريف الإنجاز:** ◐ كل سيناريو يعطي حكماً متوقَّعاً (أو رفضاً صريحاً، أو "لا حكم") مطابقاً لناتج `tibyan.domain.gates` الحقيقي فعلياً (120/120 اختباراً). **غير مكتمل:** تغطية EX-1 الكاملة، السيناريو الثامن الفعلي، وتكامل ماسح حقيقي. التفاصيل الكاملة في `doc/phases/B6-report.md`.

---

## B7 — الماسح وegress-guard والبروتوكول ◐
**التبعية:** B3+B4+B6. **نقطة التوقف:** `doc/spec/security-ops.md` اعتُمد نهائياً (`doc/DECISIONS.md#D-OWNER-5`) — لم تعد مسودة عمل.
**المهام:** الماسح (Playwright)، egress-guard (SSRF + CNAME)، بروتوكول `/agent/v1` (mTLS + توقيع Ed25519)، خدمة الإدخال والتنقيح عند المصدر، نافذة الصمت (I14)، محرك الموافقة الأساسي (E3، Consent-O-Matic كتبعية مُثبَّتة الإصدار بعد تدقيق الترخيص النهائي).
**ما اكتمل فعلياً:** egress-guard الحقيقي بطبقتين (`tibyan_scanner.ssrf`/`fetch_gate`، استثناء `*.lab` الوحيد تحت Lab Mode)؛ بوابة I8 (تفويض+SSRF) الصلبة؛ تنقيح عند المصدر (I7) فعلي مع دورة حياة `fp_key` مُختبَرة؛ ملف الفحص + I19؛ بروتوكول `/agent/v1` الكامل (سبعة مسارات) بتوقيع Ed25519 حقيقي وخادم مرجعي للاختبار؛ تحقق الموضع (لا تراجع صامت)؛ أول تكامل حقيقي من طرف لطرف (التقاط ← هرنس B6 غير المعدَّل). التفاصيل الكاملة في `doc/phases/B7-report.md`.
**ما لم يُبنَ عمداً (مُفصَح عنه، لا اختراعاً):** Chromium/Playwright الفعلي (لا وصول شبكي لـCDN التوزيع في بيئة التنفيذ هذه، `doc/DECISIONS.md#D-ENG-B7-4`)؛ محرك أتمتة الموافقة الحقيقي (E3/Consent-O-Matic، يحتاج محرّك متصفح حقيقي)؛ نافذة الصمت (I14) بمعناها الزمني الكامل (آلية `zero_window_*` DB موجودة من B3، لكن لا جلسة متصفح حقيقية تقيسها بعد)؛ mTLS الحقيقي (شهادات اختبار محلية فقط).
**تعريف الإنجاز (AC-4.7/4.8/5.4/5.5/5.19 موثَّقة فعلياً):** القيم القناريّة (fingerprints الاختبارية) لا تظهر في أي مكان؛ صفر إدخال في النافذة الأساسية؛ حماية SSRF مختبَرة فعلياً (127.0.0.1، metadata).

---

## B8 — الطابور وخط الأنابيب والمحركات الأساسية ◐ (2026-11-19، منجزة جزئياً ومتحقَّقة فعلياً على PostgreSQL حقيقي)
**التبعية:** B5+B7. ✅
**المهام المُنجزة:**
- ☑ طابور PostgreSQL حقيقي (`tibyan.ports.queue.Queue` + `tibyan.adapters.queue.postgres_queue.PostgresQueue`، ~230 سطر): `claim()` حرفي لاستعلام §4.6 (`FOR UPDATE SKIP LOCKED`)، `heartbeat`/`complete`/`fail` بـfencing حقيقي على `locked_by`، `reap_expired_leases`، `LISTEN/NOTIFY` حقيقي (`wait_for_notification` عبر `conn.notifies()`، لا استطلاع متنكِّر).
- ☑ DAG كامل (`tibyan.worker.dag`) كشريحة رفيعة مُفصَح عنها (`extract_claims`/`verify_quotes`/`detect_contradictions` مطويّة في عقدة واحدة، `doc/DECISIONS.md#D-ENG-B8-7`) + آلية انضمام ذرية (`on_stage_complete`) + علامة تطبيق واحد (`apply_stage_once`, idempotency_key=audit_id:stage).
- ☑ الفشل الجزئي: `finalize_audit` يحسم `completed`/`completed_with_limitations`/`failed` من `core.audit_stages` الحقيقية، مُثبَت بثلاث حالات مميَّزة.
- ☑ `agent_api` حقيقي كامل (`tibyan.agent_api.server`, سبعة مسارات `/agent/v1`)، تحقق Ed25519 ضد `ops.nodes.public_key` حقيقياً، مُختبَر بعميل B7 الحقيقي فوق مقبس حقيقي (401/409).
- ☑ `public_api` حدّي حصراً (إنشاء مراجعة مختبر + استعلام حالة) — ليس سطح B9 الكامل عمداً.
- ☑ أول اختبار تكامل حقيقي من طرف لطرف بالكامل في المشروع (`test_lab_pipeline_e2e.py`): طابور←agent_api←التقاط B7 حقيقي←إدخال `evid.*`←`seal_evidence`←`gates`/`predicates` الحقيقيتان←`core.verdicts` يطابق حقيقة B6.
- ☐ **محركات E1/E4/E5/E6/E7/E8 كشريحة رفيعة فقط لمسار سيناريو واحد (`s1_honors_reject`)** — السيناريو الثاني من B6 (أو أي من الستة الأخرى) لم يُوصَل بعد عبر المسار الكامل؛ المحركات نفسها (E1 استخراج ادعاءات حقيقي بالنموذج، E5 تحليل جهات كامل) لم تُبنَ بعمقها الكامل (`doc/OPEN_QUESTIONS.md#34-37`).
**تعريف الإنجاز (AC-4.5، AC-5.12):** ◐ سيناريو واحد من B6 (`s1_honors_reject`) يعمل فعلياً من البداية للنهاية (لا FakeProvider مطلوباً هنا — لا استدعاء LLM في مسار هذا السيناريو تحديداً). **غير مكتمل:** السيناريو الثاني/الباقي، ومحركات E1/E5 بعمقها الحقيقي. التفاصيل الكاملة في `doc/phases/B8-report.md`.

---

## B9 — API العام ◐ (2026-11-19، سطح R1 الكامل منجز ومتحقَّق فعلياً؛ نقاط R2/R3 مؤجَّلة صراحة)
**التبعية:** B8. ✅
**المهام المُنجزة (سطح R1 من Analysis 3 §4.7.2 + C13/C14/C16/C19 من Analysis 6 §9.1):**
- ☑ `tibyan.public_api` أعيد بناؤها بالكامل بـFastAPI (مذكور حرفياً في Analysis 3 §4.5.1 لـ`public_app`؛ `doc/DECISIONS.md#D-ENG-B9-1`) — تستبدل سقالة B8 الحدّية (إنشاء+استعلام فقط) بسطح حقيقي كامل: `POST/GET /api/v1/audits`، `GET /api/v1/audits/{id}` (بما فيها `stages[]`، C19)، `GET .../stream` (SSE حقيقي)، `GET/POST .../claims`، `.../verdicts`، `.../verdicts/{vid}` (تفصيل كامل: الاقتباس، الأدلة، الحدود، المراجعة البشرية، الصلة التنظيمية)، `POST .../cancel` (C16)، `GET /api/v1/meta` (C13)، `GET /healthz`/`readyz`.
- ☑ SSE حقيقي (`GET .../stream`) يعيد استخدام آلية `LISTEN/NOTIFY` التي بناها B8 حرفياً (`tibyan.adapters.queue.postgres_queue.listen`/`wait_for_notification`) على قناة `tibyan_progress` الموجودة فعلاً من B8 (`ops.audit_progress`/`ops.notify_progress()`، 0005_ops.sql) — لكن لم يكن لها منتِج أحداث فعلي قبل هذه الجلسة؛ أُضيفت استدعاءات `_emit_progress` حقيقية إلى `tibyan.worker.pipeline` (`record_stage_started`/`record_stage_result`/`finalize_audit`) فأصبحت أحداث `stage`/`done` حقيقية لا وهمية. ترتيب "استمع ثم اقرأ الأرشيف" (منع فجوة الأحداث، §4.7.4) مُطبَّق حرفياً.
- ☑ RFC 9457 كامل (`tibyan.public_api.errors`): قائمة مغلقة من 11 كوداً من Analysis 3 §4.7.1/§4.7.2 + Analysis 6 §7.8.2/C14 حرفياً، زائد كودان إضافيان صريحا الوسم "غير مُشتقّين من التحليل" لمخطط الرمز المميز (`doc/ASSUMPTIONS.md`). معالج استثناء واحد يضمن بنيوياً ألا يُرجع أي مسار خطأ شكلاً آخر غير `application/problem+json`.
- ☑ OpenAPI 3.1 (الافتراضي الفعلي لإصدار FastAPI المثبَّت) مولَّد من المسارات/Pydantic مباشرة، لا يدوياً؛ اختبار تغطية حقيقي (`test_every_real_route_appears_in_generated_spec`/`test_spec_has_no_undeclared_extra_paths`) يقرأ قائمة المسارات من `APIRouter.routes` نفسها (لا نسخة يدوية موازية) فيفشل تلقائياً عند أي انحراف.
- ☑ ترقيم بمؤشر (cursor) حقيقي على `/audits` (قائمة محصورة بالمستخدم) و`/claims` — مُختبَر فعلياً بصفحة ثانية حقيقية (لا محاكاة).
- ☑ حدّ معدّل حقيقي (لا Redis) يُجمِّع `ops.rate_events` الموجود فعلياً من B8 — العتبة الرقمية نفسها **تخمين محافظ مؤقت**، مُعلَّم صراحة في `doc/ASSUMPTIONS.md` بانتظار معايرة المرحلة 10.
- ☑ مخطط مصادقة رمز حامل (bearer token) **إضافي غير مُشتقّ من التحليل** (`ops.api_tokens`، هجرة 0008) لتمكين "قائمة تدقيقاتي" التي طلبتها مهمة هذه الجلسة تحديداً — لا يغيّر نموذج R1 المجهول الأصلي من §4.7.2 (طلب بلا ترويسة `Authorization` يعمل بلا تغيير)، ومُعلَّم صراحة كقرار معلَّق مراجعة المالك (`doc/DECISIONS.md#D-ENG-B9-2`).
- ☑ هجرة `0008_public_api.sql` (`ops.idempotency_keys`, `ops.api_tokens`) — إضافية بحتة، لا تعديل على أي جدول من B1-B8.
- ☑ اختبار نهاية-إلى-نهاية حقيقي فوق HTTP فعلي بالكامل (`test_public_api_e2e.py`): عميل `httpx` حقيقي → `POST /api/v1/audits` (وضع `lab`) → استهلاك SSE حقيقي بخيط خلفي أثناء تشغيل خط أنابيب B8 الحقيقي بالكامل (طابور←`agent_api`←ماسح B7 الحقيقي←إدخال أدلة←`seal_evidence`←بوابات حقيقية) → `GET` نهائي يطابق حقيقة B6 المرجعية (`consistent`/`insufficient`) — يمدّ اختبار B8 الوحيد ليغطي السطح العام لأول مرة.
- ☑ عطلان حقيقيان اكتُشفا وأُصلحا بالتشغيل الفعلي لا بالقراءة: (أ) تلوّث عبر-الاختبارات لطابوري `capture`/`pipeline` المشتركين (نفس قاعدة PostgreSQL الجلسية عبر كل ملفات `apps/api/tests/db/`) — مهام يتيمة من اختبارات شقيقة (`test_pipeline_idempotency.py` إلخ) كانت تُفشل اختبار B9 الجديد عشوائياً حسب ترتيب الجمع الأبجدي؛ أُصلح بتصفية `expected_etld1` في الاختبار + تحصين حقيقي لـ`tibyan.worker.runner.run_one_pipeline_job` (فشل مهمة واحدة معزولاً بدل إسقاط حلقة التفريغ كلها، `doc/DECISIONS.md#D-ENG-B9-3`). (ب) تصادم اسم حقل `self` مع معامل `self` المربوط في `BaseModel.__init__` عند بناء `AuditLinks` بكلمة مفتاحية — أُصلح بـ`model_validate(dict)`.
- ☐ **R2/R3 صراحة غير مبنيّة هذه الجلسة (ليست سطح R1):** `matrix`، `sessions`/`events`/`entities`/`graph`، `observations`/`coverage`/`manifest`، `report.pdf`/`bundle.zip`، `integrity`، `rerun`، `POST /verdicts/{vid}/reviews`، `legal/topics`/`legal/refs`، `POST /lens/submissions`، `GET .../documents/{docId}`/`.../artifacts/{artifactId}` (C15). `doc/OPEN_QUESTIONS.md#39`.
**تعريف الإنجاز (AC-4.6):** ☑ عقود OpenAPI مولَّدة فعلياً من المسارات/Pydantic (لا حقل `score`/`grade`/`rating`/`risk` في أي استجابة — فحص آلي حقيقي على المخطط وعلى استجابات HTTP فعلية). التفاصيل الكاملة في `doc/phases/B9-report.md`.

---

## B10 — تطبيق الويب (R1) ◐ (2026-11-20، الشرائح الأربع منجزة ومتحقَّقة فعلياً فوق B9 الحقيقية؛ `report_json`/`gate_checklist[]`/الخروج الصامت الخادميان مؤجَّلان صراحة)
**التبعية:** B9. ✅
**المهام المُنجزة:**
- ☑ شاشة البدء والتفويض (`apps/web/src/pages/SubmitPage.tsx`) — نموذج حقيقي (live/lab)، إقرار تفويض (checkbox حقيقي)، `Idempotency-Key` عشوائي لكل محاولة، يستدعي `POST /api/v1/audits` الحقيقية.
- ☑ التنفيذ الحي (`StatusPage.tsx`) — `EventSource` حقيقي على `GET .../stream`، منطقة `aria-live="polite"` واحدة، + استطلاع احتياطي كل ثانيتين عبر `GET /audits/{id}` (دفاع تعمّق حقيقي، لا حيلة اختبار فقط).
- ☑ التقرير التفاعلي (`ResultPage.tsx`) — ملخص الأحكام (عدّ لكل نوع فقط، لا مجموع، I6) ثم **قسم الخروج الصامت أولاً بعد الملخص** (مكانه في البنية صحيح؛ محتواه مُعلَن صراحة "غير متاح بعد" لأن B9 لا تملك نقطة قراءة `observations/coverage`، R2/R3) ثم بطاقات الأحكام (`VerdictCard`: الاقتباس، الأدلة، `GateChecklist` من `unmet_conditions`/`limitations` الحقيقيين، المراجعة البشرية، الصلة التنظيمية).
- ☑ قائمة/ترقيم المراجعات (`AuditsListPage.tsx`) — مؤشر cursor حقيقي ضد `GET /api/v1/audits`، برمز الحامل المؤقت (`D-ENG-B9-2`/`D-OWNER-6`) موسوماً في الواجهة نفسها كمؤقت.
- ☑ معالجة أخطاء RFC 9457 حقيقية (`ProblemBanner.tsx`) من استجابات `problem+json` فعلية (404/409/422/429 مختبَرة).
- ☑ I6 على مستوى العرض: لا `score`/`grade`/`rating`/`risk`/نسبة مئوية/`role="progressbar"` في أي مكوّن (مُثبَت بفحص نصي على كل العرض المُركَّب + axe-core)؛ لا أخضر لأي حكم، و"متسق" أزرق دائماً (`verdictPresentation.ts`)، وتباين ≥4.5:1 محسوب فعلياً (WCAG) لكل الأحكام الستة.
- ☑ RTL حقيقي: `dir="rtl"`/`lang="ar"` من B1، خواص CSS منطقية فقط (`margin-inline-*`) — مُثبَت بفحص فعلي لملفي `index.html`/`styles.css` نفسهما، لا ادّعاءً.
- ☑ إتاحة أساسية: HTML دلالي، كل حقل نموذج بـ`<label>` مرتبط برمجياً، النموذج يعمل بالكامل بلوحة المفاتيح، axe-core (`jest-axe`) بلا مخالفات على `SubmitPage`/`VerdictCard`.
- ☑ اختبار نهاية-إلى-نهاية حقيقي واحد (`src/__tests__/real-backend.e2e.test.tsx`): عملية Python حقيقية (`test-support/real_backend_harness.py`) تُشغِّل B9 الحقيقية كاملة فوق PostgreSQL حقيقي (Testcontainers) مع خط أنابيب B8 يُستنزَف باستمرار + موقع مختبر حقيقي، فيقدّم React الصفحات الثلاث فعلياً (إدخال مستخدم حقيقي ← `POST` حقيقي ← SSE حقيقي ← تقرير حقيقي يطابق حقيقة B6 المرجعية `consistent`).
- ☐ **`report_json` الموحَّد (C17) لم يُبنَ خادمياً بعد:** لا `sentence_ar`/`gate_checklist[]`/`caveats[]` مركَّبة من الخادم، ولا نقطة `GET .../report` فعلية في B9 — الواجهة تُركِّب عرضها من الحقول الحقيقية المتاحة (`label_ar`, `unmet_conditions`, `limitations`) دون تأليف جملة حكم، لكن هذا ليس C17 الكامل حرفياً. `doc/OPEN_QUESTIONS.md#42`.
- ☐ **سجل الخروج الصامت (D9) بلا بيانات فعلية:** يحتاج نقطة قراءة `observations`/`coverage` من B9 (R2/R3 لم تُبنَ). `doc/OPEN_QUESTIONS.md#43`.
**تعريف الإنجاز (AC-7.x):** ◐ تدفق كامل على المختبر ☑، RTL صحيح ☑، لا تحليلات/خطوط طرف ثالث ☑ (لا طلب لأي أصل خارجي في أي مكوّن)، لا لون أخضر أبداً ☑ (AC-7.14)، لا عمود score ☑ (AC-7.1). **غير مكتمل:** AC-7.10 (تكافؤ المحتوى بين الويب وPDF — لا PDF حقيقي بعد، `render_pdf` لا يزال `degraded`)، AC-7.13 (عارض وثيقة بالإزاحات الكاملة)، وكل معيار يعتمد على `gate_checklist[]`/`observations` الخادميين (أعلاه). التفاصيل الكاملة في `doc/phases/B10-report.md`.

---

## B11 — الإضافة Lens (R1) ◐ (2026-11-20، EXT-01/EXT-02/EXT-03 منجزة ومتحقَّقة فعلياً؛ تحميل متصفح حقيقي غير مُتحقَّق)
**التبعية:** B9+B10. ✅
**المهام المُنجزة:**
- ☑ `apps/extension/` MV3 حقيقي (`core/`+`ports/`+`adapters/`+`background/`+`content/`+`sidepanel/` React RTL) يستبدل سقالة B1.
- ☑ EXT-01 (كشف السياسة/اللافتة/النطاقات الأولية، قراءة فقط عند نقر المستخدم).
- ☑ EXT-02 ("Send to Tibyan") — `POST /api/v1/audits` بحقل `source="lens"` جديد (تعديل إضافي بحت على `apps/api`، أول لمسة له منذ B9).
- ☑ EXT-03 (لوحة جانبية RTL، ثماني شاشات، `jest-axe` بلا مخالفات).
- ☑ عزل `evid.lens_submissions` (I11) — هجرة `0009_lens.sql` + `POST /api/v1/lens/submissions`، إثبات رباعي الطبقات حقيقي (`test_lens_i11_isolation.py`).
- ☑ متجهات اختبار مشتركة (AC-8.7) + canary حقيقي (AC-8.5) + بناء MV3 قابل لـ"Load Unpacked" بنيوياً.
- ☐ **EXT-04/05/06/07/08/09 (R3/R4) غير مبنيّة عمداً** — مطابق لـ§8.2/§8.17 الحرفي، ليست فجوة.
- ☐ **تحميل فعلي في متصفح Chromium حقيقي غير مُتحقَّق** (`doc/OPEN_QUESTIONS.md#48`، نفس قيد Playwright من B7 — لا وصول شبكي لتثبيت Chromium في بيئة التنفيذ).
**تعريف الإنجاز (AC-8.x):** ◐ صلاحيات دنيا مضبوطة ببوابة CI حقيقية (`manifest.gate.test.ts`، AC-8.1) ☑، لا إرسال دون معاينة (AC-8.2) ☑، لا قيم خام تغادر (canary، AC-8.5) ☑، الحمولة=المعاينة (AC-8.6) ☑، متجهات مشتركة متطابقة (AC-8.7) ☑، كشف قراءة فقط بلا `Sec-GPC`/`DNT` (AC-8.8) ☑، أدلة الإضافة لا تُحتسب دليلاً داعماً في بطاقة حكم (AC-8.9، I11) ☑. **غير متحقَّق:** "تعمل Load Unpacked" حرفياً في متصفح حقيقي (AC-8.1's الشطر الثاني)، AC-8.10-8.14/8.16 (تعتمد على R3). التفاصيل الكاملة في `doc/phases/B11-report.md`.

---

## B12 — إغلاق R1 ◐ (2026-11-20، تدقيق كامل منجز؛ R1 ليست أخضر بالكامل، 6 فجوات معطِّلة محدَّدة)
**التبعية:** B10+B11. ✅
**المهام المُنجزة:** مراجعة فعلية (لا نظرية) لكل الثوابت I1–I19 (11 مُثبَتة بالكامل، 5 جزئية، 3 غير منفَّذة فعلياً — I10 بالذات اكتُشف اليوم أنها بلا أي كاتب حقيقي عبر `grep` مباشر)؛ فحص اكتمال كتالوج R1 الكامل (39 بنداً، Analysis 1 §2.3): 20 مكتمل/11 جزئي/8 غائب؛ تصنيف كل الأسئلة الخمسين في `doc/OPEN_QUESTIONS.md` (9 أُجيب، 35 مؤجَّل لـR2+، 6 معطِّل لإغلاق R1)؛ انحدار كامل أُعيد تشغيله فعلياً اليوم (2325 pytest + 27 web + 66 extension، صفر انحدار)؛ فحص أمني كامل (تاريخ git بالكامل + أعمدة قاعدة البيانات الحقيقية + عبارات ممنوعة): نظيف بالكامل. التفاصيل الكاملة في `doc/phases/B12-report.md`.
**غير مكتمل (الحكم النهائي، التفصيل الكامل في `doc/phases/B12-report.md#6`):** ستة فجوات معطِّلة حقيقية — (1) لا متصفح Chromium حقيقي (جذر معظم BEH/CON/SEC-02 الغائبة)، (2) `render_pdf` معطَّل دائماً (`completed` غير قابل للوصول أبداً)، (3) لا استخراج ادعاءات حقيقي بالنموذج، (4) لا `report_json`/`gate_checklist[]` خادمية + رابط `/report` معلَّق (404، اكتُشف اليوم)، (5) عطل تجمّد `claim={}` من B10 لا يزال غير مُصلَح، (6) الإضافة لم تُحمَّل في متصفح حقيقي قط.
**تعريف الإنجاز:** ◐ كل بوابة محلية (CI-محلي) تمر فعلياً (✅، أُعيد تشغيلها اليوم بالكامل)؛ **"R1 الكامل أخضر" بمعنى كل AC المعنية بـR1 — غير محقَّق** (الفجوات الستة أعلاه). التوصية: جلسة مركَّزة واحدة قبل R2 لإصلاح #5 (آمن ومحدود) ومحاولة فعلية جديدة لوصول شبكة Playwright/Chromium (لم تُعَد المحاولة منذ B7) قبل قبول الانتقال لـR2 مع هذه الفجوات مفتوحة.

---

## R2 — الخطة المفصَّلة (كُتبت عند الوصول فعلياً، 2026-11-20، كما نص §8.2؛ التفصيل الكامل في `doc/phases/R2-SCOPE.md`)
**الموافقة:** المالك وافق صراحة على المتابعة من R1 (مغلقة B0-B12b) إلى R2 في هذه الجلسة. كتالوج R2 الكامل (POL/BEH/ENT/CON/MAT/EVD/REG/AI/WEB/EXT/LAB/SEC-OPS، مستخرَج حرفياً من Analysis 1 §2.3) + تقسيمه لمراحل B13-B23 موثَّق بالكامل في `doc/phases/R2-SCOPE.md` (لا يُكرَّر هنا تفادياً للازدواج). ثلاث مراحل من الإحدى عشرة محجوبة بنقاط توقف حقيقية معروفة مسبقاً (B19/B20: Chromium حقيقي؛ B21: ترخيص Disconnect/Tracker Radar، نقطة التوقف #3 أدناه؛ B15: مزوّد LLM فعّال الرصيد).

## B13 — تغطية الأدلة (Evidence Coverage) ☑ (2026-11-20، منجزة ومتحقَّقة فعلياً)
**التبعية:** B3 (جدول `core.coverage`) + B8/B9 (بيانات `core.verdicts`/`evid.events` الحقيقية). ✅
**المهام المُنجزة:**
- ☑ `tibyan.domain.coverage` (دالة نقية، بلا I/O): نسخ حرفي لصيغ Analysis 5 §6.12.1/.2/.3 النهائية (`compute_claim_coverage`/`compute_event_coverage`/`compute_identity_coverage`/`compute_all_coverage`) — كسور `num/den` فقط، `den=0` قيمة صالحة متوقَّعة ("لا ينطبق")، لا نسبة مئوية ولا لون (I6)، فئتا C/D لا تدخلان المقام أبداً وتُفصحان في `detail` (I13).
- ☑ `tibyan.worker.stages._compute_and_insert_coverage` يُستدعى من `run_build_graph` (بعد البوابة، كما ينص §6.12.4 حرفياً) ويكتب 7 صفوف حقيقية في `core.coverage` (الجدول موجود منذ B3 بلا كاتب حتى اليوم، `doc/OPEN_QUESTIONS.md#43`).
- ☑ استبعادان حقيقيان من أربعة (`client_blocked`/`payload_status='blocked'`) من بيانات `evid.events` الحقيقية؛ الاستبعادان الباقيان (`from_challenge_page`/`CONSENT_RECORD` بعد القرار) مُفصَح عنهما صراحة في `detail["not_yet_excludable"]` لكل صف — لا بيانات حقيقية تدعمهما بعد (يحتاجان BEH-11/`core.identifier_findings`، كلاهما غير مبنيّ).
- ☑ `GET /api/v1/audits/{id}/coverage` (`routes_audits.py::get_coverage`) — 404 حقيقي قبل `build_graph`، لا صفحة فارغة توهم بتغطية صفرية.
- ☑ عميل الويب (`apps/web/src/lib/api.ts::getCoverage` + أنواع `CoverageOut`/`CoverageRowOut` في `api-types.ts`) — **لا عرض واجهة مستخدم فعلي بعد** (مُفصَح عنه، ليس فجوة خفية: نفس نمط B9→B10 حيث بُني سطح API أولاً ثم الواجهة في مرحلة لاحقة منفصلة؛ هذه المرحلة ضيّقة النطاق عمداً).
- ☑ 20 اختباراً جديداً حقيقياً (14 `apps/api/tests/test_domain_coverage.py` دالة نقية، 6 `apps/api/tests/db/test_invariants.py` قيود CHECK/append-only حقيقية على PostgreSQL) + امتداد حقيقي لاختبارين e2e قائمين (`test_public_api_e2e.py`: 200 بسبع صفوف حقيقية؛ `test_pipeline_claim_validation.py`: 404 صادق لمراجعة فاشلة لم تصل `build_graph`).
- ☑ إصلاح جانبي: `eslint.config.js` كان يفتقد globals بيئة Node لسكربتات `scripts/**/*.mjs` (`apps/extension/scripts/verify-extension-load.mjs` من B12b كان يفشل `npm run lint`/`format:check` فعلياً عند التشغيل الحقيقي اليوم — لم يكن قد شُغِّل عبر `npm run lint` الفعلي من قبل رغم ادّعاء B12b التنظيف الكامل). أُصلح ببلوك `languageOptions.globals` لـNode+`chrome` على مسار السكربتات فقط.
**غير مكتمل (مُفصَح عنه صراحة، خارج نطاق B13 الضيّق):** عرض `ZeroActionEgressSection`/قسم تغطية جديد في `apps/web` يستهلك `getCoverage` فعلياً (مؤجَّل لـB14/B18)؛ الاستبعادان المتبقيان (`from_challenge_page`/`CONSENT_RECORD`)؛ `party_relation` الحقيقي بدل تبسيط eTLD+1 الموروث من B7/B8.
**تعريف الإنجاز:** ☑ الصيغ الثلاث (§6.12.1/.2/.3) مطابقة حرفياً ومُختبَرة (20 اختباراً جديداً، صفر انحدار: 2350 يمر + 3 مُتخطّاة، كانت 2330+3 في B12b). التفاصيل الكاملة في `doc/phases/B13-report.md`.

---

## B14 — سجل الأدلة التفاعلي + حزمة التدقيق (EVD-02/05/06) ☑ (2026-11-20، منجزة ومتحقَّقة فعلياً)
**التبعية:** B13 (نفس بيانات البوابة/الأحداث) + `core.graph_nodes`/`core.graph_edges` (B2، بلا مستهلك واجهة قبل الآن) + `core.manifests` (B12b). ✅
**المهام المُنجزة:**
- ☑ `tibyan.domain.graph.build_graph` (دالة نقية، بلا I/O): تقرر مجموعة العُقد/الحواف الكاملة (ادعاء/وثيقة/جهة/حدث/جلسة/حكم/حدّ استنتاج/مرجع تنظيمي) من حقائق المراجعة الحقيقية — المفردة المغلقة نفسها من `core.graph_nodes.kind`/`core.graph_edges.type` (I17)، لا اختراع نوع جديد.
- ☑ `tibyan.worker.stages.run_build_graph` أُعيد بناؤها بالكامل لتستعلم الحقائق الحقيقية وتُدرج النتيجة (upsert) — تستبدل الزوج اليدوي الواحد (`LIMIT 1` مرتين) الذي كانت B2/B8/B13 تكتبه كشاهد مبدئي.
- ☑ `GET /api/v1/audits/{id}/graph` (`tibyan.public_api.graph::fetch_graph`) — 404 حقيقي (عبر `core.audit_stages`) قبل نجاح `build_graph`.
- ☑ `GET /api/v1/audits/{id}/bundle` (`tibyan.public_api.bundle::build_bundle_zip`) — ZIP حقيقي (`manifest.json`/`claims.json`/`verdicts.json`/`coverage.json`/`graph.json`/`README.txt`)، قراءة فقط لصفوف مختومة مسبقاً (I7/I9)، 404 حقيقي قبل `finalize`.
- ☑ واجهة الويب: `EvidenceGraph.tsx` (تخطيط أعمدة SVG تفاعلي، بلا مكتبة تخطيط جديدة — `doc/DECISIONS.md#D-ENG-B14-1`) و`DownloadBundleButton.tsx` (تنزيل حقيقي عبر `fetch`→`Blob`→`<a download>`)، مدموجان في `ResultPage`.
- ☑ 29 اختباراً جديداً حقيقياً (26 دالة نقية `test_domain_graph.py` + 3 PostgreSQL حقيقية `test_graph_and_bundle_export.py`) + امتداد حقيقي لـ`test_public_api_e2e.py`/`real-backend.e2e.test.tsx` (الأخير يثبت عرض الرسم البياني وتنزيل حزمة حقيقيين من نفس المراجعة الحقيقية).
**فجوات حقيقية مكتشَفة، غير معطِّلة لـB14 لكنها تحدّ من ثراء الرسم البياني اليوم:** `core.verdict_evidence`/`core.verdict_legal_refs`/`core.audit_entities.registry_entity_id` (ثلاثة من B2/B3) بلا كاتب حقيقي — منطق الحواف المقابلة مكتوب ومُختبَر، صفر حواف فعلية حتى يُبنى الكاتب المناسب (`doc/OPEN_QUESTIONS.md#57-60`).
**تعريف الإنجاز:** ☑ الرسم البياني يُبنى من بيانات حقيقية كاملة (لا زوج يدوي)، نقطتا API حقيقيتان ومُختبَرتان بالكامل (وحدة/PostgreSQL/HTTP/e2e)، واجهة الويب تعرض/تنزِّل بيانات حقيقية، صفر انحدار (2379 يمر + 3 مُتخطّاة، كانت 2350+3). التفاصيل الكاملة في `doc/phases/B14-report.md`.

---

## B17 — فهم السياسة العميق (POL-08/09/10) ☑ (2026-11-20، منجزة ومتحقَّقة فعلياً)
**التبعية:** مستقلة نسبياً (كما ينص `doc/phases/R2-SCOPE.md`). ✅
**المهام المُنجزة:**
- ☑ POL-08 — `tibyan.domain.vagueness` (دالة نقية، بلا I/O): أول كاشف معجمي حقيقي لأعلام الغموض الثمانية (`vagueness-codes.schema.json`) من نص الاقتباس الفعلي، ومنطق `defeating_vagueness` (`doc/spec/vagueness-relevance.md`، مكتوب هذه الجلسة — كان مُشاراً إليه من B4 بلا وجود فعلي). يستبدل `defeating_vagueness=False` الثابت الذي كان `tibyan.worker.stages.run_gate` يمرره دائماً منذ B8.
- ☑ POL-09 — `tibyan.domain.contradictions` (دالة نقية، بلا I/O): اكتشاف تناقضات قاعدي (`method="rule"`) بتقاطع (إجراء/فئة بيانات/نوع مستقبِل) + قطبية متعاكسة + شروط متوافقة + استثناء الصياغة الصريحة. `tibyan.worker.stages._detect_and_insert_contradictions` يكتب صفوفاً حقيقية في `core.contradictions` (موجود منذ B2 بلا كاتب حتى اليوم)، و`run_gate` يقرأ `internal_contradiction` من هذه الصفوف الحقيقية بدل الثابت `False` السابق.
- ☑ POL-10 — `tibyan.domain.segmentation` (دالة نقية، بلا I/O): تقسيم بهرمية العناوين + إعادة تجزئة بحدود الجمل العربية (مع استثناء الترقيم القانوني `1.`/`أ.`) وتراكب، لكل قسم أكبر من الحد. **بلا مستهلك حقيقي في أي مرحلة worker اليوم** — مُفصَح عنه صراحة (`doc/DECISIONS.md#D-ENG-B17-4`، يحتاج سلسلة استخراج لحظي متعدد المقاطع لا تزال محجوبة بنفاد رصيد LLM، `doc/OPEN_QUESTIONS.md#37`).
- ☑ API: `GET /audits/{id}/claims` و`GET /audits/{id}/verdicts/{id}` تعيدان الآن `vagueness_flags`/`ambiguity_basis` حقيقيين (حقلان موجودان في قاعدة البيانات منذ B2/B4 بلا مسار قراءة حتى اليوم).
- ☑ واجهة الويب: `AmbiguityBasisList.tsx` (جديد) + علامات أعلام الغموض على اقتباس كل حكم في `VerdictCard.tsx`.
- ☑ 53 اختباراً جديداً حقيقياً (49 دالة نقية عبر ثلاثة ملفات + 4 PostgreSQL حقيقية `test_pol_wiring_db.py`)، صفر انحدار.
**غير مكتمل (مُفصَح عنه صراحة، خارج نطاق فعلي اليوم):** `run_extract_claims` لا يزال الشريحة الرفيعة أحادية الادعاء من B8 (`doc/OPEN_QUESTIONS.md#44`)، فكاشف التناقضات الحقيقي يُنتج صفر صفوف على خط الأنابيب الفعلي اليوم (مُختبَر بقاعدة بيانات حقيقية بادعاءات مُدرَجة يدوياً فقط)؛ أنواع التناقض `SCOPE`/`PURPOSE`/`RETENTION` غير مُصنَّفة (تحتاج حكماً دلالياً يتجاوز المقارنة الحقلية)؛ لا نقطة `/contradictions` عامة جديدة (القرار: `doc/DECISIONS.md#D-ENG-B17-5`).
**تعريف الإنجاز:** ☑ الكواشف الثلاثة حقيقية ومُختبَرة باستقلالية، اثنان منها (POL-08/09) موصولان فعلياً بخط الأنابيب الحقيقي والـAPI والواجهة، صفر انحدار (2432 يمر + 3 مُتخطّاة، كانت 2379+3؛ web 36/36 كانت 33/33؛ extension 66/66 بلا تغيير). التفاصيل الكاملة في `doc/phases/B17-report.md`.

---

## B16 — الطبقة التنظيمية (REG-01/02/03/04) ☑ (2026-11-20، منجزة ومتحقَّقة فعلياً، رابع مرحلة R2)
**التبعية:** جلب فعلي لنصوص `legal_refs` (`doc/legal/sources.md`) — لا يزال كل مصدر `pending_human_verification`؛ `ref.topic_map`/`ref.legal_topics` (B2/B3، بلا بذر حتى اليوم). ✅ (لا تحتاج LLM فعّالاً ولا Chromium ولا ترخيص بيانات، نفس سبب أولوية B13/B14/B17).
**المهام المُنجزة:**
- ☑ REG-02 — `tibyan.domain.regulatory` (دالة نقية، بلا I/O): `match_topic_ids`/`resolve_regulatory_relevance`/`rows_to_persist` — الربط الحتمي الوحيد الذي يسمّيه التحليل حرفياً (Analysis 3 §4.7.2's المثال: ادعاء بشرط `CONSENT_REQUIRED` → موضوع `consent`)، مفسَّراً عبر `core.claims.condition_type` (قرار هندسي مُعلَن، `doc/DECISIONS.md#D-ENG-B16-2`).
- ☑ `0010_seed_regulatory` (هجرة Alembic جديدة، نمط `0007_seed_taxonomy` نفسه): تبذر `ref.legal_topics` (`consent`، و`international_transfer` كمدخل كتالوج بلا ربط topic_map بعد، Analysis 2 §3.16.3(4)) و`ref.topic_map` (`claim_type`/`CONSENT_REQUIRED`/`consent`) — **لا تبذر `ref.legal_refs` أبداً** (I3): كل مصدر نظامي محتمل لا يزال `pending_human_verification` حرفياً (`doc/legal/sources.md`)، ولا يمكن حتى إدراج صف فيه بلا `verified_by`/`verified_at` (قيد `NOT NULL` من B2).
- ☑ `tibyan.worker.stages._compute_and_insert_regulatory_relevance` (جديدة، تُستدعى من `run_build_graph` قبل قراءة حقائق الرسم البياني): تكتب صفوفاً حقيقية في `core.verdict_legal_refs` (موجود منذ B2/B3 بلا كاتب حتى اليوم) — **حقيقية وموصولة بالكامل، تُنتج صفر صفوف على خط الأنابيب الفعلي اليوم** لأن `ref.legal_refs` فارغة فعلاً (ليس عطلاً، بل انعكاس صادق للحجب الخارجي).
- ☑ API: `GET /audits/{id}/verdicts/{id}` — `regulatory_relevance` أصبح يدمج اللقطة المجمَّدة (`core.verdict_legal_refs`) مع مطابقة `topic_map` الحيّة، فيظهر موضوع مطابَق بلا مرجع موثّق بدل أن يختفي تماماً؛ حقلان جديدان: `topic_label_ar` و`refs[].verified_at`.
- ☑ واجهة الويب: `VerdictCard.tsx` — قسم الصلة التنظيمية يعرض الآن عنوان الموضوع (`label_ar`)، العبارة الثابتة («معلومة تنظيمية للاطلاع...»)، وعبارة «لا مرجع منظّم موثّق بعد» لكل موضوع بلا مرجع (Analysis 6 §7.7.9 حرفياً). REG-04: الطبقات الثلاث (تقني/اتساق/تنظيمي) موسومة بعناوين منفصلة داخل كل بطاقة حكم (نطاق مُعلَن أضيق من صفحة `/layers` منفصلة، `doc/DECISIONS.md#D-ENG-B16-3`).
- ☑ 20 اختباراً جديداً حقيقياً (15 دالة نقية `test_domain_regulatory.py` بنمط `itertools.product`+عشوائية مُبذَّرة + 4 PostgreSQL حقيقية `test_regulatory_wiring_db.py` + 1 `test_migrations_apply.py`)، صفر انحدار.
**فجوة حقيقية مُفصَح عنها (لا تحجب B16):** `ref.legal_refs` فارغة بالكامل — لا نص نظامي سعودي واحد اجتاز التحقق البشري بعد (`doc/legal/sources.md`، محاولتا جلب آلي فشلتا 2026-11-18). كل آلية REG-01/02/03 حقيقية ومُختبَرة، لكنها بلا محتوى تستشهد به حتى يُحمَّل نص رسمي ويُتحقَّق منه بشرياً. موضوع `international_transfer` مزروع في الكتالوج (Analysis 2 §3.16.3(4)) لكن بلا ربط `topic_map` بعد — ربطه يحتاج آلية عرض تحترم عزل `core.observations` عن `core.verdicts` (I18)، لم تُصمَّم هنا (`doc/OPEN_QUESTIONS.md#66`).
**تعريف الإنجاز:** ☑ الربط الحتمي حقيقي ومُختبَر، الكاتب موصول بخط الأنابيب الحقيقي، العرض يفرّق الطبقات الثلاث صراحة، صفر انحدار (2452 يمر + 3 مُتخطّاة، كانت 2432+3؛ web 41/41 كانت 36/36؛ extension 66/66 بلا تغيير). التفاصيل الكاملة في `doc/phases/B16-report.md`.

---

## B23 — المختبر R2 المتبقي (LAB-02) + SEC-05 + OPS-04 ☑ (2026-11-20، منجزة ومتحقَّقة فعلياً)
**التبعية:** مستقلة (`R2-SCOPE.md`'s صفها الخاص: "يمكن تنفيذه مبكراً") — نُفِّذت قبل B15/B18-B22 بترتيب الجدول، بعد B16/B17 زمنياً. ✅
**المهام المُنجزة:**
- ☑ السيناريو الثامن (`P.STOPS_AFTER_WITHDRAW`) — أُعيد فحصه بالكامل بالقراءة المباشرة لـAnalysis 4 §5.3هـ وAnalysis 5 §6.15.3: لا يزال محجوباً حقيقياً (`ref.predicate_specs` بلا صف له)، لا اختراع، الحقيقة المرجعية الصادقة الوحيدة (رفض `PredicateNotSpecifiedError`) بقيت كما هي.
- ☑ EX-1 الكامل (Analysis 5 §6.15.1 حرفياً، 622,080 تركيبة بلا عيّنة) — `apps/api/tests/test_domain_gates_ex1.py` ضد `decide_forward` الحقيقية + مرجع مستقل، PT-1/PT-5/PT-8، صفر خلاف، 6.1 ثانية. يُغلق `doc/OPEN_QUESTIONS.md#22`.
- ☑ SEC-05 — `tibyan.domain.retention` (دالة نقية، بلا اختراع TTL) + `tibyan.worker.retention.run_purge_expired_artifacts` (كاتب حقيقي لـ`evid.artifact_lifecycle(body_deleted)` + `ops.audit_log`) + `tools/run_retention_purge.py` — صفر حذف حقيقي اليوم (فجوتان خارجيتان: لا TTL مقرَّر، لا كاتب لـ`evid.artifacts`).
- ☑ OPS-04 — `tibyan.adapters.db.audit_log.write_audit_log`، أول كاتب حقيقي لـ`ops.audit_log` (B3، بلا كاتب حتى اليوم)، موصول بـ`POST /audits`/`cancel`/SEC-05 — صفوف حقيقية غير صفرية من أول استدعاء.
- ☑ هجرة جديدة `0011_ops_grants_b23` (GRANT فقط): صلاحيات `ops.audit_log`/`ops.retention_policies` لم تُمنَح قط في B3.
- ☑ 30 اختباراً جديداً حقيقياً، صفر انحدار: `uv run pytest -q -m "not live_llm"` **2482 يمر + 3 مُتخطّاة** (كانت 2452+3)، `npm test` web 41/41 وextension 66/66، `ruff`/`mypy`/`lint-imports` (7/7)/`schemas codegen --check`/`jscpd`/`tools/check_db_banned_columns.py` كلها نظيفة.
**اكتشاف غير مخطَّط مهم (لا يُغيِّر حالة B23 "منجزة"، لكنه يُحدِّث نقاط التوقف أدناه):** Chromium حقيقي + جلسة CDP حقيقية نجحتا بالكامل في بيئة التنفيذ هذه الجلسة — يناقض `D-ENG-B7-4`/B12b. لم يُبنَ عليه شيء هنا (خارج نطاق B23)، يحتاج قرار المالك.
**تعريف الإنجاز:** ☑ السيناريو الثامن أُعيد تأكيده بصدق (لا إغلاق مُخترَع)، EX-1 الكامل مبني ومتحقَّق، SEC-05/OPS-04 آليتان حقيقيتان موصولتان، صفر انحدار. التفاصيل الكاملة في `doc/phases/B23-report.md`.

---

## B19/B20 — إعادة تحقق Chromium/CDP + أول شريحة التقاط حقيقي محمي بـI8 ◐ (2026-11-21)
**التبعية:** جلسة مخصَّصة طلبتها B23 صراحة (نقطة التوقف #5 أدناه) لإعادة محاولة B7's الالتقاط الحقيقي قبل اعتبار B19/B20 غير محجوبتين.
**الحالة: ◐ جزئية بصدق، ليست ☑.** حاجزا B7 (شبكة تثبيت Playwright) وB12b (تشغيل الثنائي) أُعيد إنتاجهما من الصفر الحقيقي (لا اعتماد على ذاكرة B23 المؤقتة) ونجحا بلا خطأ، مرتين مستقلتين (Node.js وPython) — بما يؤكد اكتشاف B23 بدليل جلسة ثانية مستقلة. بُنيت فوقه أول شريحة حقيقية: `apps/scanner/tibyan_scanner/capture/egress_proxy.py` (وكيل Egress-Guard محلي حقيقي، يستدعي حرفياً `authorization.require`/`ssrf.resolve_and_pin` الموجودتين — I8 لمسار متصفح حقيقي لأول مرة) و`capture/browser_session.py` (Chromium حقيقي خلف الوكيل، جلسة CDP حقيقية، قراءة كوكيز/LocalStorage حقيقيين مع تنقيح I7 فوري). اكتشاف أمني حقيقي (تجاوز Chromium الافتراضي لأي بروكسي على أهداف loopback) وُجد وأُغلق (`--proxy-bypass-list=<-loopback>`). 7 اختبارات حقيقية جديدة (5 بروكسي + 2 بمتصفح Chromium حقيقي فعلياً)، صفر انحدار: `uv run pytest -q -m "not live_llm"` **2489 يمر + 3 مُتخطّاة** (كانت 2482+3).

**جلسة ثانية (2026-11-21، بعد موافقة المالك الصريحة على تطابق بيئة الإنتاج/CI، `doc/DECISIONS.md#D-OWNER-7` — يُغلق نقطة التوقف #5 أدناه):** خوارزميات BEH-04/06/07/08/11 وWEB-06 المحدَّدة بُنيت فعلياً، حقيقية ومُختبَرة بالكامل:
- **BEH-04 (سلسلة المُبادِر)** — `tibyan_scanner.capture.initiator_chain.build_initiator_chain` (دالة نقية، تسلّق كامل حتى أول سكربت طرف أول أو المحلّل) موصولة فعلياً داخل `browser_session.py` (تجميع بيانات `Network.requestWillBeSent`'s `initiator` حقيقية)، مُختبَرة بمتصفح Chromium حقيقي فعلياً عبر سيناريو "مدير وسوم" حرفي من Analysis.
- **BEH-11 (جدار البوت)** — `tibyan_scanner.capture.bot_wall.classify_bot_wall` (دالة نقية، ثلاثة شروط: رمز+نص معروف/CAPTCHA/محتوى فارغ) موصولة فعلياً داخل `browser_session.py` من استجابة التنقّل الحقيقية + محتوى الصفحة، مُختبَرة بمتصفح حقيقي ضد خادم 403 حقيقي بنص تحدٍّ معروف.
- **BEH-06/07 (تصنيف المعرّفات + المزامنة عبر النطاقات)** — `tibyan.domain.identifiers.classify_identifiers` (خوارزمية §5.6(ب) الكاملة بخمس خطواتها، دالة نقية) حقيقية ومُختبَرة بالكامل (19 اختباراً + عشوائية مُبذَّرة)، **بلا أي نقطة استدعاء من worker حقيقي بعد** (لا كاتب `evid.value_observations` من التقاط حقيقي أصلاً).
- **BEH-08 (مستويات E0-E3)** — `tibyan.domain.event_strength.classify_event_strength` (الجدول الحرفي الكامل) حقيقية ومُختبَرة (شبكة `itertools.product` كاملة 1280 تركيبة + عشوائية)، بنفس فجوة عدم الاستدعاء.
- **WEB-06 (PDF عبر Chromium)** — `tibyan_renderer.render_chromium.render_report_pdf_chromium` (Jinja2 autoescape، RTL، رأس/تذييل، علامة مائية، `page.pdf()` حقيقية بمتصفح Chromium) حقيقية ومُختبَرة، **مُضافة كمسار ثانٍ لا تستبدل** مسار `fpdf2`/B12b الذي لا يزال الإنتاج الفعلي يستدعيه.
- **E3 لم تُبنَ** — خارج كتالوج B19/B20 حرفياً (`doc/DECISIONS.md#D-ENG-B20-1`)، مُسندة لـB22.
- 6 اختبارات نهاية-إلى-نهاية حقيقية جديدة بمتصفح Chromium فعلياً (2 BEH-04/11 + 4 جديدة من أصل 11 في WEB-06) + عشرات اختبارات الدوال النقية، صفر انحدار. التفاصيل الكاملة في `doc/phases/B19-B20-report.md`'s القسم المُلحَق.

**غير مبنيّ/غير موصول بعد (مُفصَح عنه صراحة):** E3؛ وصل BEH-06/07/08 بخط أنابيب worker حقيقي (يحتاج أولاً كاتب `evid.value_observations`/`evid.events` من التقاط متصفح حقيقي، فجوة أعمق من مجرد "مدخلات فارغة")؛ وصل WEB-06 بـ`run_render_pdf` الإنتاجي؛ تضمين خط عربي حقيقي؛ بذر `ref.known_identifier_names`؛ تحقق محتوى بصري كامل لـWEB-06 (AC-7.10).
**تعريف الإنجاز:** ◐ الحاجز الخارجي زال (مؤكَّد مالكياً الآن)، أساس التقاط محمي حقيقي + خوارزميات BEH-04/06/07/08/11/WEB-06 الخمس جميعها حقيقية ومختبَرة. **غير مكتمل:** الوصل الإنتاجي الكامل لكل منها (أعلاه). التفاصيل الكاملة في `doc/phases/B19-B20-report.md`.

---

## B24 — كاتب الأدلة الحقيقي لإغلاق فجوة BEH-06/07/08 ◐ (2026-11-21)
**التبعية:** B20 (خوارزميات BEH-06/07/08 النقية) + B19/B20 الأولى (أساس التقاط Chromium محمي بـI8). ✅ ليست بنداً مستقلاً من كتالوج Analysis 1 §2.3 — امتداد تنفيذي يغلق `doc/OPEN_QUESTIONS.md#75` تحديداً.
**المهام المُنجزة:**
- ☑ `apps/scanner/tibyan_scanner/capture/bundle.py` (جديد، `build_capture_bundle`): يحوّل `BrowserCapturedSession` حقيقية إلى `CaptureBundle` حقيقية الشكل (`capture_kind="browser_v1"`, حقل جديد اختياري في المخطط)، موقَّعة Ed25519 حقيقياً، تربط سجل I8 بسلاسل مُبادِر BEH-04 تقريبياً (حدّ استنتاج مُعلَن، `doc/OPEN_QUESTIONS.md#80`).
- ☑ `tibyan.adapters.db.evidence_ingest.insert_browser_capture` (جديد): الكاتب الحقيقي لـ`evid.events`/`evid.value_observations` من حزمة `browser_v1` — نفس انضباط `row_hash`/append-only/I9 لكل كاتب `evid.*` آخر.
- ☑ `tibyan.worker.stages.run_analyze_behavior` (مرحلة DAG جديدة): أول نقطة استدعاء حقيقية لـ`classify_identifiers`(BEH-06/07)/`classify_event_strength`(BEH-08) — تكتب `core.identifier_findings`/`core.event_analysis` (من B2/B3، بلا كاتب حتى اليوم).
- ☑ `tibyan.agent_api.stage_hooks.on_job_completed` يتفرّع على `capture_kind` — إضافي بحت، صفر تغيير على المسار الرفيع الموروث من B8 (مُثبَت: `test_s1_honors_reject_through_the_full_real_b8_pipeline` يمر بلا تعديل).
- ☑ اختبارات حقيقية جديدة: `test_capture_bundle.py` (مُشغَّل فعلياً بمتصفح Chromium حقيقي)، `test_analyze_behavior_db.py` (يشمل `PERSISTENT_USER_ID` كاملة عبر جلستين)، `test_evidence_ingest_browser_capture_db.py`، `test_b24_browser_capture_pipeline_e2e.py` (مكتوب ومتحقَّق بالقراءة، لم يُنفَّذ فعلياً في بيئة هذه الجلسة — PostgreSQL غير متاح).
- ☑ إصلاح عطل حقيقي اكتُشف أثناء البناء: `apps/api/tests/db/conftest.py`'s `pytestmark` الخام لم يكن يُطبَّق فعلياً على أكثر من نصف ملفات الاختبار في المجلد — كانت تُخفق (ERROR) بدل التخطي النظيف حين PostgreSQL غير متاح. أُصلح بخطّاف `pytest_collection_modifyitems` حقيقي.
**فجوتان حقيقيتان جديدتان مُفصَح عنهما (لا تحجبان B24، لكنهما تحدّان من اكتماله):** الالتقاط الحقيقي يلتقط الكوكيز/التخزين بلقطة واحدة فقط لكل جلسة — BEH-06's شرط "استقرار داخل الجلسة" لا يتحقق بنيوياً أبداً من هذا المسار اليوم، فـ`PERSISTENT_USER_ID` لا يُثبَت إلا بصفوف مُدرَجة يدوياً (`#81`)؛ `fp_key_hex` عبر `/jobs/claim` لا يزال ثابتاً افتراضياً (`#82`).
**تعريف الإنجاز:** ◐ الكاتب + المرحلة + البروتوكول حقيقيون ومُختبَرون جزئياً (قاعدة بيانات مُدرَجة يدوياً + Chromium حقيقي من طرفه الآخر وحده). **غير مكتمل:** النهاية-إلى-النهاية الكاملة (Chromium حقيقي + PostgreSQL حقيقي معاً في تشغيل واحد) لم تُنفَّذ فعلياً بعد. صفر انحدار: `uv run pytest -q -m "not live_llm"` **3719 يمر + 161 يتخطّى + 3 مُستبعدة** (كانت 3870+3 حين PostgreSQL متاح في B19/B20 الثانية — الفرق يعود بالكامل لتخطّي اختبارات `apps/api/tests/db/`/`lab` في بيئة هذه الجلسة، لا لانحدار). التفاصيل الكاملة في `doc/phases/B24-report.md`.

---

## B22 — مصفوفة حالات الموافقة (CON-04/CON-06) ◐ (2026-11-21، منجزة جزئياً ومتحقَّقة فعلياً)
**التبعية:** B20/B24 (`core.identifier_findings`/`core.event_analysis` الحقيقيان) + B4 (`tibyan.domain.predicates.CONDITION_CANDIDATE_STATES`). ✅
**قرار نطاق حاسم (`doc/DECISIONS.md#D-ENG-B22-1`):** `R2-SCOPE.md`'s صف B22 يطلب حرفياً "BEH جزئياً لمصفوفة حدث×حالة الكاملة" — لا يطلب بناء E3 (مؤتمِت الموافقة، النقر الحقيقي على لافتات الموافقة). Analysis لا تربط E3 صراحة بـCON-04/CON-06 كنص واحد؛ منطق المصفوفة والمقارنة نفسه اشتقاق نقي حتمي فوق أدلة حالة الموافقة المُسجَّلة فعلاً (اليوم: `before`/`after_reject` الحقيقيتان من B19/B20، عبر بديل سلسلة الاستعلام الموجود)، فلم تُبنَ E3 هذه الجلسة — قرار نطاق مُعلَن، لا فجوة مخفية.
**المهام المُنجزة:**
- ☑ `tibyan.domain.consent_matrix` (دالة نقية جديدة): `build_consent_matrix` (مصفوفة ظاهرة×حالة، الأحكام الخمسة الحرفية من Analysis 6 §7.7.7: `observed`/`not_observed`/`not_tested`/`invalid_session`/`out_of_claim_scope`، مع التمييز الإلزامي بين `not_observed`/`not_tested`) و`check_reject_persistence` (CON-04: مقارنة خلية `after_reject` بخلية `reload_after_reject` لنفس الظاهرة).
- ☑ هجرة `0012_consent_matrix.sql` (جديدة): `core.consent_matrix_cells`/`core.consent_persistence_checks` (جدولان جديدان، بلا `row_hash` — حقائق مشتقة كـ`core.coverage`، ليستا append-only) + GRANT صريح لـ`tibyan_api`/`tibyan_worker` (لم تكونا موجودتين عند GRANT الأصلي 0006).
- ☑ `tibyan.worker.stages._compute_and_insert_consent_matrix` — يُستدعى من `run_build_graph` بعد `_compute_and_insert_coverage` مباشرة (نفس موضع REG/EVD-07)، يقرأ `core.event_analysis.phenomenon_key` الحقيقي (B24) + `evid.sessions`/`core.claims.condition_type`، يكتب صفوفاً حقيقية.
- ☑ `GET /audits/{id}/consent-matrix` (`ConsentMatrixOut`) + `AuditLinks.consent_matrix` — 404 حقيقي قبل `build_graph`، نفس انضباط `/coverage`.
- ☑ واجهة الويب: `ConsentMatrixTable.tsx` (جديد) ضمن `ResultPage` — جدول حقيقي بنفس عبارات Analysis الحرفية (رُصد/لم يُرصد/لم تُختبر/جلسة غير صالحة/لا يدحض ولا يثبت) + قائمة ثبات الرفض (CON-04)، تلبية صريحة لسطح `B/W` الذي يطلبه كتالوج CON-06 (خلافاً لـEVD-07's `B` وحدها في B13).
- ☑ **اكتشاف بيئي مهم هذه الجلسة:** خلافاً لافتراض B24 (لا Docker/Postgres إطلاقاً)، PostgreSQL حقيقي متاح فعلياً هذه الجلسة عبر Testcontainers (تأكَّد بتشغيل حقيقي) — فكل اختبارات `apps/api/tests/db/` الجديدة لهذه المرحلة عملت ضد PostgreSQL 16 حقيقي، لا تخطٍّ. كما طُبِّقت الهجرات حتى `0012_consent_matrix` فعلياً على حاوية التطوير الدائمة (`project-postgres-1`، منفذ 5433، كانت عالقة عند `0010_seed_regulatory`) بعد تشخيص أن التعليق الأولي في استدعاء `alembic` كان نفس عطل `localhost`→DNS الموثَّق سابقاً (`doc/LEARNINGS.md#55/#61`، `D-ENG-B4-8`) — حُلّ باستعمال `127.0.0.1` حرفياً، و`tools/check_db_banned_columns.py` شُغِّل حقيقياً ضدها (نظيف).
- 29 اختباراً جديداً حقيقياً (25 دالة نقية `test_domain_consent_matrix.py` + 4 PostgreSQL حقيقية `test_consent_matrix_db.py`) + 5 اختبارات واجهة ويب (`ConsentMatrixTable.test.tsx`)، صفر انحدار حقيقي: **`pytest -q -m "not live_llm"` 3896 يمر + 3 مُستبعدة** (13 عطل بيئي سابق الوجود غير مرتبط، مُفصَح عنه في `doc/phases/B22-report.md`)، `ruff`/`mypy`/`lint-imports` (7/7)/`schemas codegen --check`/`npm typecheck/lint/format:check`/`jscpd` كلها نظيفة، web **46/46** (كانت 41/41)، extension **66/66** (بلا تغيير).
**غير مكتمل (مُفصَح عنه):** `reload_after_reject`/`after_accept` لا تزالان بلا جلسات حقيقية على خط الأنابيب (يحتاج استبدال/امتداد E3 مستقبلاً)؛ عرض المصفوفة بخيار "حسب الادعاء" (بدل "حسب الظاهرة" فقط) لم يُبنَ.
**تعريف الإنجاز:** ◐ منطق المصفوفة/ثبات الرفض حقيقي ومختبَر بالكامل، موصول بخط الأنابيب الحقيقي وبواجهة الويب (`B/W`). **غير مكتمل:** أعمدة `reload_after_reject`/`after_accept` تبقى `not_tested` على البيانات الحقيقية حتى يُبنى مصدر حقيقي لهاتين الحالتين. التفاصيل الكاملة في `doc/phases/B22-report.md`.

---

## B28 — Scanner Runtime: تشغيل مسار الالتقاط الحقيقي عبر عمليات منفصلة ☑ (2026-11-27، امتداد تشغيلي، ليست بنداً من كتالوج Analysis 1 §2.3)
**التبعية:** B7 (البروتوكول/SSRF/التوقيع)، B8 (`agent_api`/الطابور)، B19-B20/B24 (التقاط Chromium حقيقي + كاتب أدلة `browser_v1`). ✅
**الفجوة التي أغلقتها:** كل منطق `fetch_policy`/`run_sessions` كان حقيقياً ومُختبَراً لكن بلا أي عملية مستقلة تستهلكه خارج pytest — لا `agent_api` قائم كعملية، لا حلقة ماسح أصلاً.
**المهام المُنجزة:**
- ☑ `apps/api/tibyan/agent_api/__main__.py` (جديد): `python -m tibyan.agent_api` — `DATABASE_URL`/`TIBYAN_AGENT_API_HOST`/`PORT` من البيئة (افتراضي `127.0.0.1:8100`)، بلا `--reload`، يستعمل `make_agent_api_server` القائمة بلا تعديل.
- ☑ `tools/register_scan_node.py` + `packages/tibyan-common/tibyan_common/node_identity_file.py` (جديدان): تسجيل عقدة ماسح idempotent — مفتاح Ed25519 محلي محفوظ بلا طباعة أبداً (`TIBYAN_NODE_KEY_FILE`)، `pool='sa'` + `capabilities.vantage_verified=false` (تصريح محلي صريح، `doc/ASSUMPTIONS.md#A55`).
- ☑ `apps/scanner/tibyan_scanner/__main__.py` (جديد): حلقة ماسح حقيقية — `claim` ← تنفيذ حسب `stage` (`fetch_policy`: `guarded_fetch` خام، P2 مؤجَّلة عمداً؛ `run_sessions`: `run_browser_session`/`build_capture_bundle` الحقيقيتان، `capture_kind="browser_v1"`) ← `complete`/`fail` بكود مغلق، نبض قلب أثناء التنفيذ، إيقاف نظيف عند SIGINT/SIGTERM، بلا أي استيراد لـ`tibyan` (`lint-imports` يُثبته بنيوياً).
- ☑ `scripts/start-local.sh`/`stop-local.sh`/`verify-local.sh`/`LOCAL_RUN.md` (كانت موجودة غير مودَعة من جلسة سابقة، وُسِّعت لا أُعيدت كتابتها): تشغيل/إيقاف/فحص الثلاثة أعلاه.
- ☑ `apps/api/tests/db/test_b28_process_e2e.py` (جديد): اختبار عملية-إلى-عملية حقيقي — أربع عمليات OS مستقلة فعلياً (API/Worker/agent_api/الماسح عبر `subprocess.Popen`)، سيناريو `s1_honors_reject` كاملاً حتى حكم `consistent` حقيقي؛ زائد اختبار فشل صادق (هدف `*.lab` غير قابل للوصول) واختبار أمني (مفتاح غير مسجَّل ← 401 + canary كوكيز غائب عن كل السجلات).
**اكتشاف دقّة حقيقي مُفصَح عنه (لا يحجب الإنجاز):** `_phenomena_for_audit` لا يميّز الطرف الأول عن الثالث عند تعيين `matches_recipient` — تمتصّه عتبة `evidence_level` حالياً، خارج نطاق هذه المهمة ("لا إصلاح Worker").
**صفر انحدار:** `uv run pytest -q -m "not live_llm"` **3986 يمر + 4 مُستبعدة** (كانت 3978+4 — +8 بالضبط اختبارات B28 الجديدة) + 5 فشلاً موجوداً مسبقاً (`routes_audits.py` غير مودَع، خارج النطاق) + 13 عطلاً بيئياً سابق الوجود. `ruff`/`mypy`/`lint-imports` (7/7) نظيفة. تفصيل كامل `doc/phases/B28-report.md`.

---

## B29 — Policy Acquisition (F3) + E1 Claim Extraction (F4) + دقّة المطابقة ◐ (2026-11-27)
**التبعية:** B28 (الماسح/agent_api كعمليات حقيقية)، B5 (محوّل مزوّدي LLM). ✅
**Part A (F3) ☑:** اكتشاف رابط السياسة (معجم ar/en من `lexicon.ts`)، جلب Chromium حقيقي عند قوالب JS فارغة، سقف حجم/رفض PDF حقيقيان في `fetch_gate.guarded_fetch`، HTML→نص بـ`beautifulsoup4` (MIT، `doc/licenses.md`)، `policy_text` المستخدم يتجاوز الماسح. `run_validate_target` لا يشترط `claim` لمسار E1.
**Part B (F4) ☑ بحدود مُفصَحة:** `LLMProvider.extract_claims` (Pydantic، I17) في الثلاثة مزوّدين + Fake/Replay. `run_extract_claims` الحقيقي: تقسيم/سقف مقاطع/تحقق اقتباس حرفي/N ادعاء حقيقي. PA (`doc/spec/predicate-assignment.md`) **مسودة صريحة (نقطة توقف 5)** — 4 محمولات فقط من أصل 10. `run_match`/`run_gate` مُعمَّمان لـN ادعاء (`doc/OPEN_QUESTIONS.md#99` مُغلَق جزئياً). القبول الحي نُفِّذ فعلاً (`TIBYAN_RUN_LIVE_LLM=1`) — الثلاثة مزوّدين معطَّلون حياً الآن، عائق مُسجَّل لا مُستبدَل بـFake.
**Part C ☑:** `tibyan.domain.recipient_match` يصلح ثغرة B28 §5-A (`matches_recipient` كان "أي حدث" بصرف النظر عن الطرف الأول/الثالث، `doc/OPEN_QUESTIONS.md#93` مُغلَق). سيناريوهان DB-wiring حقيقيان (أ: طرف أول فقط لا يصل Direct، ب: طرف ثالث موثَّق يصل Direct) — ليسا موقعَي مختبر HTML جديدين كاملين (تقليص نطاق مُفصَح، ميزان وقت).
**غير مكتمل (مُفصَح):** `doc/spec/predicate-assignment.md` يحتاج موافقتك/إكماله لبقية المحمولات الستة؛ لا أرقام دقة حية حقيقية لـE1 حتى يستقر مزوّد LLM واحد (`#37`)؛ سيناريوها (أ)/(ب) عند مستوى DB لا مستوى عملية-إلى-عملية كاملة.
**صفر انحدار:** `pytest -q -m "not live_llm"` **4078 يمر + 5 مُستبعدة** (كانت 3986+4) + نفس 5 فشلاً/13 عطلاً بيئياً سابقَي الوجود بالضبط، `ruff`/`mypy`/`lint-imports` (7/7) نظيفة. تفصيل كامل `doc/STATE.md`.

---

## B15+ — بقية مراحل R2 (B15, B18, B21) ثم R3 ثم R4 ☐
التفصيل الكامل لكل مرحلة (العنوان، البنود المغطاة، التبعيات، نقاط التوقف المحجوبة) في `doc/phases/R2-SCOPE.md#2`. كل مرحلة تُفصَّل أكثر عند الوصول إليها فعلياً (نفس القاعدة)، إن كشف التنفيذ الفعلي تفاصيل لم يتوقَّعها هذا الترتيب الأولي.
**تعريف الإنجاز لكل معلَم (R2/R3/R4):** من التحليل (R2: العمق الكامل بكل تصحيحات C1–C20 مفعَّلة، البوابات الكاملة، Evidence Graph، تغطية الأدلة — هاتان الأخيرتان ☑ الآن مع B13/B14. R3: مواءمة عربي/إنجليزي، أنماط الموافقة المضلِّلة، الإضافة الكاملة بوضع المراقبة الحية، الفحص الذاتي كاختبار انحدار دائم. R4: مؤجَّل بالكامل، لا تفاصيل بناء الآن).

---

## نقاط التوقف المُسجَّلة فعلياً حتى الآن (القسم 8.3)
1. B3/B7 ينتظران موافقتك على `doc/spec/security-ops.md` (مسودة، لا نص مصدر رسمي).
2. B6 ينتظر موافقتك على `doc/spec/lab-and-benchmark.md` (نفس السبب).
3. ~~قرار ترخيصي غير محسوم: بيانات Disconnect/Tracker Radar غير التجارية~~ **أُغلق (B21، 2026-11-21):** موافقة المالك الصريحة أن تبيان نموذج أولي داخلي غير تجاري في هذه المرحلة (`doc/DECISIONS.md#D-OWNER-8`، يُثبِّت `D-OWNER-1`) — سجل الجهات (`ref.entities`) مزروع الآن فعلياً من كلا المصدرين (20,190 جهة، `doc/licenses.md#B21`). **يُعاد التقييم وجوباً قبل أي إطلاق تجاري.**
4. لا قرار بعد حول استعمال OpenWPM/exodus كخدمات منفصلة (GPLv3/AGPLv3) بدل إعادة التنفيذ الكاملة — إن احتجنا هذا المسار لاحقاً فهو نقطة توقف جديدة حينها.
5. **(تحديث B19/B20، 2026-11-21) قيد Chromium (`D-ENG-B7-4`) أُعيد إنتاجه وأُثبت زواله في بيئتي تنفيذ مستقلتين الآن (B23 ثم جلسة B19/B20 المخصَّصة)، من الصفر الحقيقي في الثانية (لا اعتماد على ذاكرة B23) وجانبي Node.js وPython معاً.** أساس التقاط حقيقي محمي بـI8 بُني ومختبَر فوقه (`doc/phases/B19-B20-report.md`). **لا يزال غير مؤكَّد لبيئة الإنتاج/CI الفعلية تحديداً** (هذه جلسة تنفيذ إضافية، وليست تلك البيئة) — **لا يزال يحتاج تأكيداً صريحاً من المالك على تطابق بيئة الإنتاج/CI** قبل اعتبار B19/B20 "غير محجوبتين بثقة كاملة" وقبل البدء بخوارزميات BEH-04/06/07/08/11/WEB-06/E3 المحدَّدة (لم تُبنَ بعد، `doc/phases/B19-B20-report.md`'s جدول §5).
