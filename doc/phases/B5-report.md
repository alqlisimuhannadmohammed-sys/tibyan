# B5-report.md — محوّل LLM

**التاريخ:** 2026-11-19. **الحالة:** ◐ طبقة المحوّل/السقوط التلقائي منجزة ومتحقَّقة بـ`ruff`/`mypy`/`import-linter`/`pytest` حقيقيين (الأرقام الفعلية في §2)؛ أداة `llm_probe` (AI-06) و`provider_profile.json` لا تزالان مفتوحتين (§6). **التبعية:** B4 (مغلقة، `tibyan.domain.gates.LlmResult`/`Ceiling` هما أرض القياس، ولم يُعدَّلا).

## 0. التحقق من ادّعاء B4 قبل البدء

قُرئ `apps/api/tibyan/domain/gates.py` فعلياً (لا من ملخص) قبل أي كتابة كود. التأكيد: `LlmResult` (سطر 111) هو `dataclass(frozen=True)` بثلاثة حقول فقط (`valid: bool`, `relation: str | None`, `ceiling: Ceiling | None`)، يُستهلك في نقطتين فقط: `_llm_unmet()` (يُستدعى فقط حين `rule is Ceiling.DIRECT` المحسوبة حتمياً مسبقاً) و`_agreement()` (يفحص `relation` فقط). **لم يُعدَّل `gates.py` في هذه الجلسة إطلاقاً** — `git diff` في نهاية الجلسة لا يلمس هذا الملف.

## 1. ما بُني

| الوحدة | المسؤولية | ملاحظة تصميم |
|---|---|---|
| `apps/api/tibyan/ports/llm.py` | منفذ `LLMProvider` (`Protocol`)، `LlmMatchRequest`/`LlmRunOutcome`، تسلسل `LLMProviderError` المغلق (Quota/Unavailable/Authentication/Response/AllProvidersFailed) | `LlmRunOutcome` **بلا** حقل `ceiling`/`verdict`/`legal_ref` — إنفاذ بنيوي لـ"النموذج لا يرفع حكماً أبداً" (§3) |
| `tibyan/adapters/llm/gemini.py`/`deepseek.py`/`grok.py` | المزوّدون الثلاثة الحقيقيون، شكل REST الحالي محقَّق حياً (§4) | المفتاح في ترويسة لا في URL (Gemini)؛ `httpx.Client` قابل للحقن للاختبار |
| `tibyan/adapters/llm/fake.py`/`replay.py` | مزوّدان وهميان بلا شبكة | أساس كل الاختبارات الآلية الملتزمة (CLAUDE.md) |
| `tibyan/adapters/llm/base.py` | تصنيف أخطاء HTTP مشترك + تحقق Pydantic للإجابة (I17/I3) | دالة تصنيف واحدة لا ثلاث نسخ (DRY) |
| `tibyan/adapters/llm/prompting.py` | بناء الموجّه + دفاع حقن موجّهات + تنقية استشهادات قانونية شبيهة (I3) | الحقل الوحيد الذي يحمل نص الادعاء/السلوك مُسيَّج بعلامة لا يمكن كسرها من داخل النص نفسه |
| `tibyan/adapters/llm/redaction.py` | تنقية فعلية (لا اتفاقية) لقيم المفاتيح من أي نص سيُسجَّل | مُختبَرة بمحاولات تسريب متعمَّدة (§5) |
| `tibyan/adapters/llm/fallback.py` | `FallbackLLMClient`: Gemini←DeepSeek←Grok، إعادة محاولة محدودة على `LLMUnavailableError` فقط، فشل صريح `LLMAllProvidersFailedError` | لا سقوط صامت إلى سلوك رابع غير معلَن |
| `tibyan/adapters/llm/config.py` | `.env`→سلسلة مزوّدين، `PROVIDER_REGISTRY` نقطة التوسعة الوحيدة | مزوّد رابع = سطر تسجيل + سطر `.env`، صفر تعديل مستدعٍ |
| `tibyan/adapters/llm/client.py` | `LLMClient.assess_match(request, *, deterministic_ceiling)` — الموضع الوحيد الذي يبني `LlmResult`/`Ceiling` من نشاط النموذج | كاش يُتجاوَز عمداً عند `Ceiling.DIRECT` (Q2)؛ لا مسار يُنتج `Ceiling` أعلى مما مرَّره المستدعي (§3) |
| `tibyan/adapters/llm/env_loading.py` | محمّل `.env` مصغَّر، للفحص الحي الاختياري فقط | لا يُستعمل في أي مسار اختبار آلي ملتزم |

## 2. التحقق (أوامر حقيقية ونواتجها)

| الأمر | النتيجة |
|---|---|
| `uv.exe run ruff check .` | `All checks passed!` (بعد إصلاح 31 مخالفة أسلوب حقيقية — ترتيب استيراد، وسيطات غير مستعملة، أسطر طويلة، استثناء عام — ظهرت في أول تشغيلة على ملفات B5 الجديدة فقط) |
| `uv.exe run mypy` | `Success: no issues found in 39 source files` (بعد إصلاح 3 أخطاء حقيقية: `tibyan_schemas` بلا `py.typed`، `type: ignore` زائد، إرجاع `Any` من دالة مُعلَنة `str`) |
| `PYTHONUTF8=1 uv.exe run lint-imports` | `Contracts: 5 kept, 0 broken` |
| `uv.exe run pytest -q` (كامل المشروع، `--basetemp` صريح لتفادي عطل صلاحيات Windows على `%TEMP%`) | **`2081 passed, 3 skipped, 1 warning in ~30s`** (كانت 1997 قبل B5؛ +87 اختباراً جديداً، 3 مُتخطّاة عمداً هي `live_llm` المعطَّلة افتراضياً؛ 0 كسر) |
| `TIBYAN_RUN_LIVE_LLM=1 uv.exe run pytest -q -m live_llm apps/api/tests/test_llm_live_smoke.py -s` | **`3 passed`** — تفصيل النتائج الحقيقية في §6 (كلها فشل مزوّد مصنَّف بشكل صحيح، لا نجاح استخراج) |

لا تراجع عن 1997 اختبار B4 — كل ما يمر سابقاً لا يزال يمر.

## 3. إثبات "النموذج لا يرفع حكماً أبداً" — بنيوياً وسلوكياً معاً

**النصف البنيوي** (`apps/api/tests/test_ports_llm.py::test_llm_run_outcome_has_no_ceiling_or_verdict_shaped_field`): فحص مباشر لحقول `dataclasses.fields(LlmRunOutcome)` — الحقول هي `{"relation", "note"}` فقط، لا شيء يحمل `ceiling`/`verdict`/`legal_ref`/`score`/`rating`/`grade`/`risk` في اسمه. هذا يعني أن "رفع الحكم" **غير قابل للتعبير في النوع نفسه** الذي يبنيه أي مزوّد — لا قيد توثيقي يمكن تجاوزه سهواً.

**النصف السلوكي** (`apps/api/tests/test_adapters_llm_client.py::test_a_lying_always_contradicts_provider_never_exceeds_the_deterministic_ceiling`): مزوّد وهمي يكذب ويُرجع `CONTRADICTS` دائماً مهما طُلب منه، مُجرَّب على كل قيم `Ceiling` الثلاث (`INSUFFICIENT`, `POTENTIAL`, `DIRECT`) عبر `LLMClient.assess_match`. في كل الحالات، `result.ceiling` إما `None` أو **مطابق حرفياً** لقيمة `deterministic_ceiling` التي مرَّرها المستدعي — أبداً لا قيمة أعلى. هذا يثبت أن `LLMClient` نفسه (الموضع الوحيد الذي يبني `Ceiling` من نشاط النموذج) لا يملك مساراً برمجياً واحداً لتجاوز هذا القيد، لا أن المزوّدين "الصادقين" فقط يحترمونه.

**إعادة تفسير Q2 (`min(run1,run2)`):** بما أن `LlmRunOutcome` لا يحمل `ceiling` لكل تشغيلة، "الأدنى" أُعيد تفسيره كقاعدة اتفاق (كلا التشغيلتين يُرجعان نفس `relation` غير الفارغ، وإلا `valid=False`) — مسجَّل كقرار محافظ صريح يحتاج تأكيد المالك (`doc/OPEN_QUESTIONS.md#25`، `doc/DECISIONS.md#D-ENG-B5-3`)، لا اختراعاً صامتاً.

## 4. شكل REST الحقيقي لكل مزوّد (محقَّق حياً عبر `WebFetch`، 2026-11-19)

| المزوّد | النقطة | المصادقة | الجسم | النموذج الافتراضي |
|---|---|---|---|---|
| Gemini | `POST https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent` | ترويسة `x-goog-api-key` (لا `?key=` في الرابط — المفتاح لا يظهر في أي سجل URL) | `{"contents":[{"role":"user","parts":[{"text":...}]}]}` | `gemini-flash-latest` (اسم مستعار دائم التحديث من Google، لا اسم مُثبَّت بتاريخ) |
| DeepSeek | `POST https://api.deepseek.com/chat/completions` (متوافق OpenAI) | `Authorization: Bearer` | `{"model":...,"messages":[{"role":"user","content":...}],"response_format":{"type":"json_object"}}` | `deepseek-flash` (الاسم الحالي فعلياً؛ `deepseek-chat` القديم لم يعد مذكوراً في توثيق الأسعار الحي) |
| xAI/Grok | `POST https://api.x.ai/v1/responses` (نفس شكل curl الحرفي في `tools.txt.txt`) | `Authorization: Bearer` | `{"model":...,"input":...}` | `grok-4.7` (يطابق `GROK_MODEL_DEFAULT` المحجوز في `.env.example` منذ B0) |

كل اسم نموذج قابل للتجاوز عبر `.env` (`GEMINI_MODEL`/`DEEPSEEK_MODEL`/`GROK_MODEL_DEFAULT`) بلا تعديل شيفرة.

## 5. تنقية الأسرار — مُختبَرة بمحاولة تسريب فعلية، لا بالاتفاقية

`tibyan/adapters/llm/redaction.py::redact_text`/`redact_headers`/`safe_log_line` تُختبَر في `test_adapters_llm_redaction.py` بإنشاء سلاسل نصية تحمل قيماً **شبيهة الشكل** بمفاتيح حقيقية (بادئة + طول مطابقان، قيم مُصطنَعة بالكامل — **ليست** المفاتيح الحقيقية، انظر §7) مُدمَجة داخل رسالة خطأ/ترويسة، ثم يُتحقَّق أن السلسلة الناتجة لا تحتوي القيمة الأصلية إطلاقاً. هذا يثبت أن التنقية **فحص فعلي** (regex على شكل المفتاح + اسم الترويسة معاً)، لا حذفاً بالاتفاقية يمكن لأي مطوّر مستقبلي نسيانه.

## 6. الفحص الحي الفعلي (`TIBYAN_RUN_LIVE_LLM=1`) — نتيجة حقيقية، بلا قيم حساسة

| المزوّد | النتيجة | التصنيف |
|---|---|---|
| Gemini | `ReadTimeout` (مهلة اتصال، قد تكون عطلاً شبكياً عابراً في بيئة التنفيذ هذه لا رصيداً) | `LLMUnavailableError` |
| DeepSeek | HTTP 402، الرسالة العامة "Insufficient Balance" | `LLMQuotaExceededError` (بعد الإصلاح؛ راجع §6.1) |
| xAI/Grok | HTTP 403، الرسالة العامة "used all available credits or reached its monthly spending limit" | `LLMQuotaExceededError` (بعد الإصلاح؛ راجع §6.1) |

**لا نجاح استخراج حقيقي حدث** — المزوّدون الثلاثة بلا رصيد/حصة فعّالة حالياً بالمفاتيح الموجودة في `.env`. هذا **لا يُسقط B5 كطبقة محوّل** (العقد والسلسلة والتصنيف كلها مُختبَرة بالكامل على Fake/Replay)، لكنه يعني أن `llm_probe` (AI-06، §7) لن تنتج بيانات حقيقية حتى تُجدَّد الأرصدة — راجع `doc/OPEN_QUESTIONS.md#27`.

### 6.1 تصحيح تصنيف فعلي اكتُشف بهذا الفحص نفسه

قبل الإصلاح، `classify_status()` كانت ستُصنِّف HTTP 402 كـ`LLMResponseError` عامة، وHTTP 403 كـ`LLMAuthenticationError` دائماً — كلاهما خطأ فعلي لهاتين الحالتين تحديداً (رصيد منتهٍ، لا مفتاح فاسد ولا جسم غير مفهوم). الإصلاح: فحص كلمات الفوترة/الحصة في نص جسم الاستجابة (`_QUOTA_KEYWORDS` مُوسَّعة لتشمل `insufficient.balance`/`all available credits`/`spending limit`) **قبل** قواعد الحالة العامة. مُثبَت بثلاثة اختبارات جديدة في `test_adapters_llm_base.py` تستعمل نص الخطأ الحرفي المُرصود فعلياً (بلا أي قيمة مفتاح) — راجع `doc/DECISIONS.md#D-ENG-B5-4`.

## 7. خطأ ذاتي اكتُشف وصُحِّح قبل أي إيداع

المسودة الأولى لـ`test_adapters_llm_redaction.py` استعملت قيم المفاتيح الحقيقية الثلاثة من `tools.txt.txt` حرفياً كثوابت اختبار — انتهاك مباشر لتعليمات هذه المهمة. اكتُشف بـ`grep` استباقي على توقيعات المفاتيح الحرفية عبر كل الملفات الجديدة/المعدَّلة **قبل** أي `git add`، لا بمراجعة خارجية لاحقة. استُبدلت فوراً بقيم وهمية مُصطنَعة (نفس البادئة/الطول، محتوى مختلف بالكامل) تكفي لاختبار التعابير النمطية نفسها. تحقَّق نهائي: `grep` على الجذع الحرفي الكامل لكل مفتاح من الثلاثة عبر `apps/`, `packages/`, `doc/`, `.env.example`, `pyproject.toml` — صفر تطابق. `.env`/`tools.txt.txt` نفسهما يبقيان غير متتبَّعين (`git status` نظيف، `git check-ignore -v` يؤكد كليهما).

## 8. ما لم يُبنَ عمداً

- **`llm_probe` (AI-06) و`provider_profile.json`:** تحتاج مفاتيح فعّالة الرصيد (§6)؛ لم تُبنَ هذه الجلسة لأن قياسها بأرقام "حقيقية لا مُعلَنة مسبقاً" (§6.4) بلا رصيد فعلي سينتج أرقاماً مزيَّفة بالضرورة (كل محاولة ستفشل بنفس خطأ الحصة). `doc/OPEN_QUESTIONS.md#26-27`.
- **E6 (قرينة، محرك الحكم الفعلي الذي يستدعي `LLMClient.assess_match` من داخل حساب `rule_ceiling` قبل تمريره لـ`decide_forward`):** غير مبني بعد — خارج نطاق B5 (طبقة المحوّل فقط). `LLMClient.assess_match` جاهز ليُستدعى من E6 متى بُني، بتوقيعه الحالي بلا تعديل متوقَّع.
- **تدوير/حماية متقدّمة للمفاتيح (مدير أسرار تشغيلي حقيقي):** `.env` يبقى الآلية الوحيدة، كما في B0-B4؛ لا بنية تحتية أسرار إنتاجية موجودة بعد (نفس الفجوة المسجَّلة من B3، `doc/OPEN_QUESTIONS.md#16`).

## 9. التوصية لـB6

`doc/PLAN.md#B6` (المختبر — مولّد مواقع معلَّم + Ground Truth) **لا يعتمد على رصيد LLM فعلي** ويمكن أن يبدأ فوراً. بالتوازي، تجديد رصيد مزوّد واحد على الأقل (الأرخص عملياً على الأرجح: DeepSeek، "Insufficient Balance" فقط لا حصة شهرية) يسمح بإغلاق `llm_probe`/`provider_profile.json` كبند مُعلَّق وحيد من B5 دون انتظار B6 بالكامل.
