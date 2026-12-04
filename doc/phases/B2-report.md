# B2-report.md — المواصفات والعقود

**التاريخ:** 2026-11-18. **الحالة:** ☑ منجز فعلياً ومتحقَّق محلياً (كل بوابة شُغِّلت فعلياً، لا افتراضاً). **التبعية:** B1 (مغلقة).

## 1. ما بُني

### 1.1 `packages/schemas/src/schema/taxonomy/` — 29 قاموساً مغلقاً
كل ملف `{stem}.schema.json` تعداد نصي مغلق (`type:"string"`, `enum:[...]`) موسوم بـ:
- `description`: المصدر الحرفي في `Analysis/` (رقم القسم الفعلي بعد تصحيح ترقيم الملفات — انظر §4 أدناه) وآلية الإنفاذ الفعلية في PostgreSQL.
- `x_taxonomy.version/kind/backing/terms[]`: إصدار المفردة، نوعها في `ref.taxonomy_terms.kind` (أو ملاحظة أنها نوع PostgreSQL أصيل/قيد CHECK/جدول مخصَّص بدلاً من ذلك)، وقائمة `{code, label_ar, label_en}` لكل كود — جاهزة لبذر B3 دون اختراع.

القوائم: `data-categories`, `actions`, `purposes`, `recipient-types`, `recipient-scope`, `conditions`, `polarity`, `modality`, `vagueness-codes`, `verifiability-class`, `testable-predicates`, `limitation-codes`, `observation-types`, `banner-outcomes`, `event-type`, `party-relation`, `identifier-class`, `identifier-detection`, `consent-state`, `entity-confidence`, `verdict-kind`, `verdict-ceiling`, `match-relation`, `unmet-condition-codes`, `ambiguity-basis-codes`, `entity-category`, `capture-failure-codes`, `source-kind`, `charset-class`.

### 1.2 `packages/schemas/src/schema/*.schema.json` — 6 مخططات كائن
- `claim.schema.json` — Analysis 2 §3.4.1 (كامل، مع تسويتين مسجَّلتين في `doc/DECISIONS.md#D-ENG-B2-2/3`: `score`→`quote_match_ratio`، `action`→`actions[]`).
- `event.schema.json` — Analysis 2 §3.5.2 (الشكل المنطقي المُثرى بعد E4/E5؛ الشكل الخام قبل الإثراء في `capture-bundle.schema.json`).
- `entity.schema.json` — Analysis 2 §3.6.3.
- `verdict.schema.json` — أُعيد توظيفه بالكامل من "الأحكام الستة" (B1) إلى سجل `core.verdicts` الكامل بعد تصحيحات C1-C12 (Analysis 3 §4.5.3 + Analysis 4 §5.14 + Analysis 5 §6.13)؛ الأحكام الستة نفسها صارت `taxonomy/verdict-kind.schema.json` (`VerdictKind`، لا `Verdict`).
- `manifest.schema.json` — I10، الحقول الملزمة من Analysis 4 §5.9(هـ) حرفياً؛ ثلاثة حقول فرعية (`zero_window_and_decision_params`, `target_authorization`, `provider_profile`) تُركت حرة الشكل عمداً لأن تفاصيلها لم تُحسم بعد (`doc/OPEN_QUESTIONS.md#13`).
- `capture-bundle.schema.json` — بروتوكول `/agent/v1/jobs/{id}/complete`؛ I7 مفروض هيكلياً (لا خاصية `value` في أي كائن قيمة، `additionalProperties:false`).

### 1.3 تمديد `packages/schemas/codegen/generate.py`
من "تعداد نصي مغلق فقط" (B1) إلى: كائنات متداخلة (تسمية حتمية `<أب><الحقل>[Item]`، لا تخمين صيغة جمع/مفرد)، مصفوفات، `$ref` بين ملفات (محلول عبر `$id` + `referencing`/آلية urljoin القياسية لـJSON Schema، لا مسارات ملفات يدوية)، نمط `anyOf:[X,{"type":"null"}]` للاختياري (X قد يكون `$ref` أو كائناً مضمَّناً)، `"type":[T,"null"]`، تعداد مضمَّن (`Literal`)، `format:"date-time"`، قيود `minimum/maximum/min*Length/min*Items` (`Field(ge=…, min_length=…)`)، حقول محجوزة بايثونياً (`class`→`class_`+`alias`). يولّد الآن Pydantic v2 (`models.py`) وواجهات TypeScript (ضمن `index.ts` نفسه، بلا ملف منفصل حفاظاً على مسار الاستيراد الحالي `@tibyan/schemas`).

### 1.4 `packages/schemas/testvectors/` — 12 متجهة اختبار
`claim/` (×3: نفي ملتزم، ممارسة وصفية، احتمال غامض)، `event/` (×2: قبل الموافقة بمعرّف، بعد الرفض بلا مخالفة)، `entity/` (×2: جهة إعلانية موثَّقة، CDN مجهولة)، `verdict/` (×3: أدلة غير كافية بتكرار واحد، تناقض مباشر مستوفٍ كل شروط البوابة، إفصاح غائب عكسي)، `manifest/` (×1)، `capture-bundle/` (×1، متّسقة المعرّفات بين المصفوفات).

### 1.5 اختبارات جديدة
- `packages/schemas/tests/test_taxonomy_and_models.py`: I17 (29 حالة: كل تعداد يملك `label_ar`/`label_en` لكل كوده)، I6 (مسح كل عضو تعداد وكل حقل Pydantic مولَّد)، I5 (رفض `limitations=[]`)، I7 (قبول رصد بصمة فقط، رفض `value` خام فعلياً).
- `packages/schemas/tests/test_testvectors.py`: كل متجهة تُتحقَّق مرتين مستقلتين (JSON Schema الخام عبر `jsonschema.Draft7Validator`+`referencing.Registry` مبني من كل `$id`، وPydantic المولَّد) + فحص توافق أسماء الحقول بين التمثيلين.
- `test_verdict_enum.py` حُدِّث لاسم `VerdictKind`.

## 2. كيف تحقَّق (أوامر حقيقية ونتائجها الفعلية)

| الأمر | النتيجة الفعلية |
|---|---|
| `python packages/schemas/codegen/generate.py` | توليد ناجح لـ`enums.py`+`models.py`+`index.ts` |
| `python packages/schemas/codegen/generate.py --check` | `OK: generated schema files are up to date.` |
| تلاعب بـ`models.py` (`claim_id: str  # TAMPERED`) + `--check` | فشل فعلي مع `diff` دقيق يسمّي `src\generated\python\tibyan_schemas\models.py` تحديداً |
| تلاعب إضافي بـ`index.ts` (`export interface Claim { /* TAMPERED */`) + `--check` | فشل فعلي مع `diff` لكلا الملفين معاً (Python وTS) في نفس التشغيلة |
| إعادة `generate.py` بلا `--check` ثم `--check` مجدداً | `OK: generated schema files are up to date.` — تراجع نظيف مُثبَت |
| `uv run ruff check .` | `All checks passed!` |
| `uv run mypy` | `Success: no issues found in 17 source files` |
| `uv run pytest -q` | `67 passed` (كانت 8 في B1) |
| `PYTHONUTF8=1 uv run lint-imports` | `Contracts: 5 kept, 0 broken` (راجع §4 لسبب الحاجة لـ`PYTHONUTF8=1`) |
| `npm run typecheck` | 3/3 حزم (`web`, `extension`, `schemas`) نظيفة، بما فيها `VerdictKind` الجديد |
| `npm run lint` | `0 problems` |
| `npm test` | 2/2 حزمة اختبار تمر |
| `npm run format:check` | بعد `prettier --write` على ملفات JSON المولَّدة يدوياً: نظيف |
| `npx jscpd --config .jscpd.json` | نظيف (0 تكرار) |
| `git status` | نظيف من الأسرار؛ `.env`/`tools.txt.txt` غير متتبَّعين (`!!` في `git status --ignored`) |
| اختبار Pydantic حي: `CaptureBundle.model_validate({...، "value_observations":[{..., "value":"RAW_COOKIE_VALUE_LEAK"}]})` | `ValidationError` فعلي (ليس توثيقاً فقط) — I7 مُنفَّذ هيكلياً |

## 3. تسويات تصنيفية مسجَّلة (مطلوبة صراحة من المهمة)

راجع `doc/DECISIONS.md#D-ENG-B2-1..9` للتفصيل الكامل. ملخص:
1. `score`→`quote_match_ratio` (I6).
2. `action`(مفرد)→`actions[]` (مطابقة عمود DB).
3. `claim_type` بقي نصاً حراً عمداً (لا قائمة مغلقة في التحليل).
4. `identifier-detection` اعتمد `two_session` (تسمية عمود DB الفعلي) لا `two_session_test` (تسمية العيّنة التوضيحية).
5. ثلاثة أعمدة (`banner_outcome`, `charset_class`, `identifier_findings.detection` قيم) موصوفة كقائمة مغلقة نصاً لكن بلا `CHECK`/`CREATE TYPE` في مخطط §4.5 المنشور — مُسجَّلة في `doc/OPEN_QUESTIONS.md#11` لتُحسم في B3.
6. `Verdict`→`VerdictKind` (مطابقة `ref.verdict_kind`)، مع تحديث كل المستهلكين (`apps/web`, `apps/extension`, اختبارات B1).

## 4. ما هو حقيقي مقابل ما هو محدود عمداً

**حقيقي ومُتحقَّق فعلياً:**
- خط الأنابيب الكامل JSON Schema → Pydantic v2 + TS، مع `$ref` حقيقي بين 35 ملفاً (6+29)، مُثبَت بتلاعب/تراجع فعليين على المجموعة الكاملة.
- كل الأحكام الستة في `core.verdicts` (i1_direct/potential_gate/consistent_gate/missing_gate بعد C1-C12) ممثَّلة بأعمدتها `g_*` حرفياً في `verdict.schema.json`، مع متجهتي اختبار تستوفيان الحالتين المتطرفتين (`direct_contradiction` بكل الشروط، `insufficient_evidence` بتكرار واحد).
- I7 مُنفَّذ هيكلياً مرتين (JSON Schema + Pydantic `extra=forbid`)، لا توثيقاً فقط.

**محدود عمداً (مسجَّل في `doc/OPEN_QUESTIONS.md`، ليس إغفالاً):**
- `manifest.schema.json`: ثلاثة حقول فرعية حرة الشكل (`zero_window_and_decision_params`, `target_authorization`, `provider_profile`) — تفاصيلها الدقيقة تنتظر قراءة §5.12 الكاملة وقياس `llm_probe` الفعلي (B5).
- `claim.claim_type` نص حر، ليس قاموساً مغلقاً — التحليل لم يحسمه.
- لا هجرة SQL فعلية بعد (مهمة B3 صراحة)؛ هذا B2 ينتج فقط JSON Schema + الشيفرة المولَّدة + متجهات الاختبار.
- بوابتا `gitleaks` الفعلي و`docker compose build` ما زالتا فجوتي تحقق بيئة من B1، غير متأثرتين بـB2 (لم تُعاد محاولتهما هنا لأن بيئة التنفيذ لم تتغيّر).

## 5. اكتشاف بيئي فرعي (مُسجَّل بصدق)

تشغيل `lint-imports` على هذا المستودع على Windows فشل بخطأ ترميز (`'charmap' codec can't decode byte 0x81`) عند قراءة `tibyan_schemas/models.py` المولَّد حديثاً (يحوي نصوصاً عربية في docstrings من أوصاف JSON Schema). هذا تكرار لمشكلة مرصودة سابقاً في B1 (`doc/LEARNINGS.md#10`) من مصدر مختلف هذه المرة (الشيفرة المولَّدة لا ملف الإعداد). **الحل المُثبَت:** تشغيل الأمر مع `PYTHONUTF8=1` في البيئة. هذا ليس خللاً في B2 بل في سلوك الترميز الافتراضي لبايثون على Windows (cp1252)، ويجب أن يكون `PYTHONUTF8=1` جزءاً من بيئة أي أمر Python يُشغَّل على Windows في هذا المشروع من الآن فصاعداً (CI على `ubuntu-latest` غير متأثر عادة، لكن سيُتحقَّق فعلياً أول تشغيل CI حقيقي).

## 6. المخاطر

- **تحديد `claim_type` كنص حر** قد يسمح لاحقاً بانجراف فعلي في تسميات مختلفة لنفس النوع المنطقي من ادعاء (مثلاً "DATA_SHARING" مقابل "SHARING_DATA") قبل أن يُحسم كقاموس مغلق — خطر منخفض الآن (لا استخراج فعلي بعد)، لكن يجب حسمه قبل B5/B8 (استخراج فعلي بـLLM) لتفادي حاجة إعادة تصنيف ادعاءات قديمة.
- **ثلاثة أعمدة بلا CHECK فعلي رغم القائمة المغلقة نصاً** (§3 أعلاه) — إن لم تُحسم في B3، تبقى الحماية الوحيدة طبقة التطبيق (JSON Schema/Pydantic)، مخالفةً لمبدأ A6 ("قاعدة البيانات خط الدفاع الأخير").
- **حقول المانيفست الحرة الثلاثة** قد تحتاج إعادة تشكيل (schema migration) فور حسم §5.12/`llm_probe` فعلياً في B5 — مقبول الآن لأن `additionalProperties:true` لا يمنع إضافة حقول فرعية مُلزمة لاحقاً دون كسر التوافق للخلف.

## 7. ما يحتاجه B3

B3 (قاعدة البيانات) يبني الهجرات 0001-0005 مباشرة فوق هذا العقد:
- أسماء الأعمدة والقيود في `core.verdicts`/`core.claims`/`evid.events`/إلخ يجب أن تطابق حرفياً ما في `verdict.schema.json`/`claim.schema.json`/`event.schema.json` الآن (لا إعادة تسمية صامتة).
- بذر `ref.taxonomy_versions`/`ref.taxonomy_terms` مباشرة من `x_taxonomy.terms` في كل ملف `taxonomy/*.schema.json` (29 ملفاً) — سكربت بذر بسيط يقرأ هذه الملفات، لا كتابة يدوية مكرَّرة.
- حسم `doc/OPEN_QUESTIONS.md#11` (إضافة CHECK/CREATE TYPE لثلاثة أعمدة) قبل أو أثناء كتابة هجرة 0003 (الأدلة).
- `doc/spec/security-ops.md` لا يزال نقطة توقف محتملة لـB3 (موروثة من B1/PLAN.md، غير متأثرة بـB2).
