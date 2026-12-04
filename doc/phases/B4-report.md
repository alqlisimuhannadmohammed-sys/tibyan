# B4-report.md — `domain` النقي

**التاريخ:** 2026-11-19. **الحالة:** ☑ منجز، متحقَّق بـ`ruff`/`mypy --strict`/`import-linter`/`pytest` حقيقيين (الأرقام الفعلية في §2). **التبعية:** B3 (مغلقة، قيود `core.verdicts` الحقيقية هي أرض القياس).

## 1. ما بُني — `apps/api/tibyan/domain/`

| الوحدة | المسؤولية | المصدر الحرفي |
|---|---|---|
| `normalize.py` | N1-N7 + `OffsetMap` (NFKC لكل نقطة ترميز على حدة، N2-N7 حذف/توحيد) | Analysis 2 §3.10.1، Analysis 4 §5.3ج (خاصية الإزاحة الإلزامية) |
| `verifiability.py` | تصنيف A/B/C/D + قاعدة V0 (أسبق من كل شيء، C11) | Analysis 2 §3.4.2، Analysis 5 §6.13 (C11) |
| `predicates.py` | مُخصِّص المحمولات الأربعة المبذورة فعلياً (`ref.predicate_specs`)؛ البقية ترفع `PredicateNotSpecifiedError` صراحة | Analysis 4 §5.3هـ/§5.8ب، Analysis 5 §6.4 |
| `gates.py` | `decide_forward`/`decide_reverse` (نسخ حرفي للمواصفة) + `Ceiling`/`Decision`/`FwdFacts`/`RevFacts`/`ExceptionSweep`/`LlmResult` + `to_forward_gate_record`/`to_reverse_gate_record` (تحويل مباشر لأعمدة `core.verdicts`) | Analysis 5 §6.2-§6.14 بالكامل (C1-C12 مطبَّقة) |
| `limitations.py` | `derive_limitations()` — I5 مضمونة بنيوياً (كودان غير مشروطين دائماً) | Analysis 5 §6.10 |
| `verdict_gate.py` | (من B1، بلا تعديل) `is_closed_verdict` — يستعمله `gates.Decision.__post_init__` الآن فعلياً | — |

**الكاشف بين الادعاءات وبوابات الحكم:** `gates.py` لا يستورد `predicates.py`/`verifiability.py` (ولا العكس) — كل وحدة مستقلة، تُركَّب من مستدعٍ أعلى (E6 المستقبلي) لا من `domain/` نفسها، تفادياً لأي تبعية دائرية أو افتراض ترتيب استدعاء.

## 2. التحقق (أوامر حقيقية ونواتجها)

| الأمر | النتيجة |
|---|---|
| `python -m uv run ruff check .` | `All checks passed!` (بعد إصلاح 61 مخالفة أسلوب حقيقية — أسطر طويلة بتوثيق عربي حرفي + وسيطتا اختبار غير مستعملتين — ظهرت في أول تشغيلة على ملفات B4 الجديدة فقط) |
| `python -m uv run mypy` | `Success: no issues found in 25 source files` (شامل `--strict` على `tibyan.domain.*` الخمسة الجديدة) |
| `PYTHONUTF8=1 python -m uv run lint-imports` | `Contracts: 5 kept, 0 broken` — `domain-is-pure` لم ينكسر رغم استيراد `tibyan_schemas` (مسموح: ليس في `forbidden_modules`) |
| `python -m uv run pytest -q` (كامل المشروع، المسار القياسي الكامل: Testcontainers من الصفر، بعد إصلاح `D-ENG-B4-8`) | **`1997 passed, 1 warning in 33.86s`** (كانت 123 قبل B4؛ 1870 اختباراً جديداً في `domain`/`tests` النقية + 6 جديدة في `tests/db` + البقية موروثة من B1-B3 دون كسر؛ التحذير الوحيد مصدره `testcontainers` نفسها — `DeprecationWarning` لاستعمال `testcontainers.postgres` بدل `testcontainers.community.postgres`، لا علاقة له بشيفرة هذه الجلسة) |
| `python -m uv run pytest -q apps/api/tests --ignore=apps/api/tests/db` (نطاق B4 فقط، بلا PostgreSQL) | **`1870 passed in 2.47s`** |
| `python -m uv run pytest -q apps/api/tests/db` (61 اختباراً، المسار القياسي بعد الإصلاح) | **`61 passed`** |

## 3. كيف أثبتت الثوابت فعلياً (لا "نفّذته" فقط)

- **I4** (جهة دون `documented` لا تدخل Direct/Potential): الشرط `f.entity_conf not in ("documented","verified")` مكتوب حرفياً داخل `_contradiction()`، ولا مسار آخر في `decide_forward` يتجاوزه. `test_pt9_entity_below_documented_never_reaches_direct_or_potential` (`apps/api/tests/test_domain_gates.py`) يُشغِّله على شبكة استقصاء شاملة 2×3×4×3×2=144 تركيبة (الثقة × طريقة الاقتباس × أعلى مستوى دليل × عدد التكرار × تحقق الشرط) ويتحقق أن الحكم لا يكون أبداً `direct_contradiction`/`potential_inconsistency`.
- **I5** (حدود غير فارغة دائماً): `derive_limitations()` تضيف `scope_pages_limited`/`no_authenticated_state` في أول سطرين من الدالة بلا أي شرط — لا يوجد مسار إرجاع مبكر قبلهما. `test_never_returns_empty_list_i5` يُشغِّلها على 400 تركيبة من `itertools.product` (مُقتطعة بـ`islice` من أصل أكبر) عبر كل الأبعاد المؤثرة (الاتجاه، `unmet`، الفئة، حمولة غير مقروءة، نافذة صمت، قص الجلسة، تصنيف آخر، الوضع، الموضع).
- **I13** (فئة C/D لا تصل Direct/Potential/Consistent): `decide_forward` يفحص `f.verifiability in ("C","D")` **أول سطر فعلي** في الدالة، قبل أي فحص آخر — إرجاع مبكر صريح (`_non_observable`)، لا فلترة لاحقة يمكن نسيانها. `test_pt8_class_c_or_d_never_reaches_direct_potential_or_consistent` يُشغِّله على 1152 تركيبة (الفئة × المحمول × القطبية × العلاقة × التناقض الداخلي × الغموض المُبطل × التكرار × ثقة الجهة) ويتحقق أن الحكم الناتج ليس أبداً واحداً من الثلاثة الممنوعة، لأي تركيبة من بقية الحقائق.
- **I16** (ادعاء مرتبط بغرض يحتاج PA2 لـDirect): الشرط `f.purpose_bound and (f.purpose_attr or 0) != 2` — يعامل `None`/`PA0`/`PA1` جميعاً كفشل. `test_pt1_purpose_bound_without_pa2_prevents_direct` و`_with_pa2_still_reaches_direct` يثبتان الاتجاهين معاً.

## 4. التحقق التكاملي ضد قيود `core.verdicts` الحقيقية

`apps/api/tests/db/test_gate_db_roundtrip.py` يبني قرارات حقيقية بـ`decide_forward`/`decide_reverse`، يحوّلها بـ`to_forward_gate_record`/`to_reverse_gate_record` + `derive_limitations`، ويُدرجها في `core.verdicts` عبر نفس مساعدات B3 (`_fixtures.insert_verdict`) على **PostgreSQL 16 حقيقي** — أربع حالات قبول (`direct_contradiction`/`potential_inconsistency`/`insufficient_evidence`/`consistent`) وحالة عكسية (`missing_disclosure`)، بالإضافة إلى حالة رفض متعمَّد (تحوير `g_entity_confidence` بعد القرار النقي يدوياً، لمحاكاة عطل مستقبلي، والتأكد أن `psycopg.errors.CheckViolation` حقيقي يرفضه القيد لا الشيفرة فقط).

**نتيجة فعلية في بيئة هذه الجلسة:** Docker Desktop في هذه الجلسة تذبذب فعلياً بنمط مشابه لِما وثَّقه B3 (`doc/LEARNINGS.md#19`)، لكن بمظهر جديد مختلف هذه المرة: `testcontainers` نجح فعلياً في جلب الصورة وتشغيل الحاوية وتطبيق الهجرات (تحقَّق مباشرة عبر `docker exec ... psql -c "\dn"` بينما كانت `pytest` لا تزال "عالقة" ظاهرياً)، لكن الاتصال اللاحق عبر اسم المضيف `localhost` من داخل عملية Python (وليس من `psql` مباشرة) تعلَّق لدقائق طويلة بلا أي استعلام وصل فعلياً لخادم PostgreSQL (`pg_stat_activity` خالٍ من أي اتصال عميل طوال التعليق) — نمط يطابق مشكلة ترتيب حل DNS IPv6/IPv4 المعروفة لـ`localhost` على Windows+WSL2+Docker أكثر مما يطابق بطء Postgres نفسه. **التحقق الفعلي البديل الذي نجح** (مطابق لنمط B3's "أنشئ مثيلاً تحت سيطرتك" حين يتعطل المسار القياسي): حاوية `postgres:16` أُنشئت يدوياً بـ`docker run` مباشرة (لا `testcontainers`)، والهجرات طُبِّقت عبرها (`seeded: {'ref.predicate_specs': 4, ...}` — تطابق فعلي مع D-ENG-B4-0)، ثم:
- `pytest apps/api/tests/db/test_gate_db_roundtrip.py -v` (بعنوان `127.0.0.1` صريحاً، لا `localhost`) → **`6 passed in 2.39s`**، وكل الحالات الست مذكورة بالاسم في السطر التالي.
- `pytest apps/api/tests/db -q` الكامل (61 اختباراً، موروثة من B3 + الجديدة) → **`61 passed in 5.24s`**.
- `pytest -q` الكامل بنفس الاتصال → **`1997 passed in 9.04s`** (السطر أعلاه).

أسماء الاختبارات الست الناجحة فعلياً في `test_gate_db_roundtrip.py`: `test_pure_direct_contradiction_output_is_accepted_by_the_real_db`، `test_pure_potential_inconsistency_output_is_accepted`، `test_pure_insufficient_evidence_output_is_accepted`، `test_pure_consistent_output_is_accepted`، `test_mutated_direct_contradiction_output_is_rejected_by_the_real_db` (يتحقق فعلياً من `psycopg.errors.CheckViolation` حقيقي، لا نظرياً)، `test_reverse_missing_disclosure_round_trips`. الحاوية اليدوية أُزيلت بعد التحقق (`docker rm -f`) — لا أثر دائم على بيئة التطوير.

## 5. المحمولات المتبقية بلا تنفيذ (ولماذا، بالضبط)

`ref.predicate_specs` مبذورة فعلياً بأربعة صفوف فقط (ليس خمسة كما ورد خطأً في توثيق B3 — تصحيح `doc/DECISIONS.md#D-ENG-B4-0`): `P.NO_ID_TO_RECIPIENT`، `P.NO_CONN_BEFORE_CONSENT`، `P.COOKIE_CATEGORY_DISCLOSED`، `P.NONE_TESTABLE`. الستة الباقية — `P.NO_ID_AFTER_REJECT`، `P.RECIPIENT_DISCLOSED`، `P.STOPS_AFTER_WITHDRAW`، `P.NO_CROSS_SITE_ID`، `P.NO_FINGERPRINTING`، `P.CONSENT_HONORED` — ترفع `PredicateNotSpecifiedError` صراحة في `evaluate_predicate()`، لأن `doc/spec/predicate-assignment.md` (الموعود به في Analysis 4 §5.3هـ) لم يُكتب، ولا ملف تحليل مقروء يعطي `required_level`/`states_rule` الحتميين لها. هذا هو الأثر الآمن المقصود (`doc/OPEN_QUESTIONS.md#14`)، لا عطلاً.

## 6. تصحيحات/قرارات مُطبَّقة من C1-C12 (أعيد اشتقاقها من المصدر، لا من ملخص B3)

كل تصحيح من C1-C12 أُعيد تتبّعه من مصدره الأصلي (Analysis 4 §5.14 لـC1-C6، Analysis 5 §6.13 لـC7-C12) لا من افتراض أن B3 غطّت كل الأثر: C1-C6/C11 تؤثر على **منطق** البوابة (لا شكل الأعمدة فقط)، وهي ما بُني حرفياً في `gates.py`/`verifiability.py` هذه المرحلة تحديداً — B3 بنت الأعمدة التي تستوعب نتائجها، لا منطقها هي نفسها. C7-C10/C12 أعمدة/قيود DB بحتة، بُنيت فعلياً في B3؛ `to_forward_gate_record`/`to_reverse_gate_record` في هذه المرحلة يُخرجان القيم التي تملأ تلك الأعمدة بالضبط (الأسماء الحرفية نفسها). لا تصحيح جديد اكتُشف في هذه القراءة الثانية لم يكن موثَّقاً أصلاً في `doc/DECISIONS.md`/`doc/spec/gates.md`.

## 7. ما لم يُبنَ عمداً في هذه المرحلة (وأين يُبنى)

- **الإنتروبيا (E4):** `doc/DECISIONS.md#D-ENG-B4-6`/`doc/OPEN_QUESTIONS.md#23` — تنتمي لـ`packages/tibyan-common` (مشتركة بين scanner/API)، لا لـ`domain/`؛ لا مستدعٍ فعلي بعد (E4 نفسها غير مبنية).
- **التجزئة القانونية (`row_hash`):** مبنية فعلياً في B3 (`apps/api/tibyan/adapters/db/canonical_hash.py`) — لم تُكرَّر هنا (DRY)، ولا علاقة مباشرة لها بمنطق البوابة نفسه (تخص `evid.*`، لا `core.verdicts`).
- **تغطية الأدلة (`coverage`، Analysis 5 §6.12):** لم تُطلب صراحة في تعليمات هذه المهمة، وتعتمد على بيانات حقيقية من E2-E8 غير موجودة بعد — تُبنى عند B8/B9 حين توجد أحداث حقيقية لتُحسب عليها.

## 8. التوصية لـB5

محوّل `LLMProvider` (Gemini ← DeepSeek ← Grok/xAI) هو الخطوة التالية المنطقية، **مستقل تقريباً عن B4 فعلياً لا نظرياً فقط:** `tibyan.domain.gates.LlmResult` (الذي بُني هنا) هو **كل** ما تحتاجه البوابة من النموذج — قيمة مسجَّلة `{valid, relation, ceiling}`، لا استدعاء حي. يعني هذا أن B5 يمكن أن تُبنى وتُختبَر بالكامل (`FakeProvider`/`ReplayProvider` أولاً، ثم المزوّدون الفعليون) دون أي تعديل في `domain/gates.py` نفسه — المُستهلك الفعلي لمخرجات B5 هو E6 (محرك قرينة، لم يُبنَ بعد) الذي يملأ `LlmResult` من استدعاءين مستقلين (Q2: مرتان فقط حين `rule_ceiling=DIRECT`) ويمرره إلى `decide_forward` تماماً كما تفعل اختبارات هذه المرحلة. يبقى `llm_probe` (AI-06، 30-50 مثالاً عربياً/إنجليزياً فعلياً) هو المجهول الحقيقي الوحيد (جودة الاستخراج/التقييم بالعربية القانونية)، ولا علاقة له بصحة منطق `domain/` نفسه.
