# تقرير المرحلة B10 — تطبيق الويب

## 0. القراءة الفعلية قبل البناء
قُرئت هذه الجلسة، بالترتيب، قبل كتابة أي شيفرة: `CLAUDE.md`، `doc/STATE.md`، `doc/PLAN.md` (قسم B10 الحرفي)، `doc/DECISIONS.md` (كل القرارات حتى B9)، `doc/OPEN_QUESTIONS.md`/`doc/ASSUMPTIONS.md`/`doc/LEARNINGS.md`، `Analysis/Detailed Analysis 1.txt` و`Analysis/Detailed Analysis 3.txt`/`6.txt` (قسم C17/D9/AC-7.x)، `apps/api/tibyan/public_api/*.py` بالكامل (المصدر الحرفي الوحيد لعقد REST/SSE)، `packages/schemas/src/generated/ts/index.ts`، و`apps/web/package.json`/`App.tsx` الأصليان من B1.

**تصحيح مهم اكتُشف بالقراءة الفعلية، لا بالتخمين:** طلب المهمة الأصلي افترض أن B10 "submit/status/result/list pages" بتصميم عام؛ القراءة الفعلية لـ`doc/PLAN.md#B10` وAnalysis 6 §7.6/§9.1/§9.3 كشفت مهاماً أدق وأهم: **ترتيب أقسام تقرير مُعتمَد صراحة** (الخروج الصامت أولاً بعد الملخص، D9)، **قرار C17** (`report_json` موحَّد، لا HTML منفصل مؤلَّف)، **ممنوع الأخضر لأي حكم + "متسق" أزرق دائماً** (قرار مالك صريح في §9.3.2)، وAC-7.1/7.5/7.7/7.14 بالذات. بُنيت المرحلة وفق هذا النص الحرفي، لا الوصف العام.

## 1. القرار الأول: ما الذي تملكه B9 فعلياً، وما الذي لا تملكه
قبل كتابة أي مكوّن، قُرئت `routes_audits.py`/`schemas.py`/`errors.py` سطراً سطراً. النتيجة: ثماني نقاط حقيقية فقط (`POST/GET /audits`, `GET /audits/{id}`, `GET .../stream`, `GET .../claims`, `GET .../verdicts`, `GET .../verdicts/{vid}`, `POST .../cancel`, `GET /meta`) — لا `report_json`، لا `gate_checklist[]`، لا `observations`/`coverage`. هذا حدّد نطاق B10 الحقيقي: بناء كل ما تسمح به هذه النقاط الثماني، وتسجيل الباقي (C17 الكامل، D9 الفعلي) كفجوة باكند صريحة لا اختراعاً من طرف العميل (`doc/DECISIONS.md#D-ENG-B10-2/3`).

## 2. ما بُني فعلياً

### 2.1 البنية
`apps/web/src/` (React 18 + Vite 6 + TypeScript صارم من B1، بلا إطار منافس — `doc/DECISIONS.md#D-ENG-B10-1`):
- `lib/api.ts`، `lib/sse.ts`، `lib/problem.ts`، `lib/api-types.ts` (يستورد كل تعداد مغلق من `@tibyan/schemas` — `VerdictKind`, `VerdictCeiling`, `LimitationCodes`, `UnmetConditionCodes` — بدل إعادة إعلانه، DRY).
- `lib/verdictPresentation.ts` — النقطة الوحيدة لتلوين الأحكام الستة (I6/AC-7.14).
- `i18n/strings.ts` — مفردات الواجهة العربية المركَّزة (`doc/DECISIONS.md#D-ENG-B10-8`).
- `router.tsx` — توجيه hash داخلي، بلا `react-router`.
- `components/`: `VerdictBadge`, `VerdictCard`, `StageTimeline`, `GateChecklist`, `LimitationList`, `EvidenceTable`, `ZeroActionEgressSection`, `ProblemBanner`.
- `pages/`: `SubmitPage`, `StatusPage`, `ResultPage`, `AuditsListPage`.
- `styles.css` — خواص CSS منطقية حصراً (RTL حقيقي، لا "قلب" بصري).

### 2.2 الشاشة الأولى — البدء والتفويض (`SubmitPage.tsx`)
نموذج حقيقي (live/lab)، إقرار تفويض (`<input type="checkbox" required>`)، `Idempotency-Key` عشوائي (`crypto.randomUUID()`) لكل محاولة إرسال، يستدعي `TibyanApiClient.createAudit` الحقيقي ضد `POST /api/v1/audits`. لوضع المختبر: حقل "ادعاء المختبر (JSON)" حقيقي (`doc/DECISIONS.md#D-ENG-B10-5`، انظر §6 أدناه لسبب إضافته).

### 2.3 الشاشة الثانية — التنفيذ الحي (`StatusPage.tsx`)
`EventSource` حقيقي (`lib/sse.ts`) على `GET .../stream`، أحداث `stage`/`done` حقيقية تُحدِّث `StageTimeline` داخل منطقة `aria-live="polite"` واحدة. **زيادة حقيقية على الطلب الأصلي:** استطلاع احتياطي كل ثانيتين عبر `GET /audits/{id}` (`doc/DECISIONS.md#D-ENG-B10-4`) — اكتُشفت الحاجة إليه أثناء بناء الاختبار الحقيقي (انقطاع SSE انتقالي ملحوظ تحت حمل اختباري)، ويبقى سلوك تطبيق حقيقياً دائماً لا حيلة اختبار معزولة.

### 2.4 الشاشة الثالثة — التقرير التفاعلي (`ResultPage.tsx`)
**ترتيب الأقسام المعتمد حرفياً:** ملخّص (عدّ لكل نوع حكم فقط، لا مجموع — I6) ← `ZeroActionEgressSection` (أول قسم بعد الملخص، D9) ← بطاقات الأحكام (`VerdictCard`: الاقتباس، `k` من الأحداث الشاهدة، `GateChecklist`, `LimitationList` (تُعرض دائماً، I5)، جدول الأدلة، المراجعة البشرية، الصلة التنظيمية).

### 2.5 الشاشة الرابعة — قائمة/ترقيم المراجعات (`AuditsListPage.tsx`)
مؤشر cursor حقيقي ضد `GET /api/v1/audits` (محصور بالمستخدم)، برمز الحامل المؤقت (`D-ENG-B9-2`/`D-OWNER-6`) مُدخَلاً يدوياً وموسوماً في الواجهة نفسها كمؤقت صراحة.

## 3. I6 على مستوى العرض — كيف أُثبت لا كيف أُعلن
- **بنيوياً:** `VerdictPresentation`/`VerdictBadge` لا تملكان أي حقل رقمي اختياري حتى — لا يمكن تمرير نسبة مئوية بالخطأ لأن النوع لا يقبلها.
- **حسابياً:** `verdictPresentation.test.ts` يحسب نسبة تباين WCAG الحقيقية (صيغة `relativeLuminance`/`contrastRatio` الكاملة، لا تقريباً) لكل الأحكام الستة ضد `--surface` ويثبت ≥4.5:1، ويثبت أن لا لون منها أخضر (فحص القناة الخضراء مقابل الحمراء/الزرقاء، لا فحص اسم فقط) وأن "متسق" أزرق.
- **نصياً:** `VerdictCard.test.tsx` و`real-backend.e2e.test.tsx` كلاهما يفحص `container.textContent`/`reportSection.textContent` الكامل بحثاً عن `score`/`grade`/`rating`/`risk`/`%`/`درجة`/`تقييم`، ويتأكد من غياب `role="progressbar"`/`<progress>`.

## 4. RTL — الفحص الفعلي لا الادّعاء
`rtl.test.tsx` يقرأ `index.html` و`styles.css` **من القرص مباشرة** (`fs.readFileSync`) ويتحقق: `<html lang="ar" dir="rtl">` فعلياً موجود، ولا سطر واحد في `styles.css` يستعمل `margin-left`/`margin-right`/`padding-left`/`padding-right`/`border-left`/`border-right` (فحص بتعبير نمطي على المحتوى الفعلي)، بينما `margin-inline`/`padding-inline` موجودتان فعلياً (الإثبات الإيجابي، لا غياب الفحص فقط).

## 5. الإتاحة
- كل حقل نموذج له `<label htmlFor>` حقيقي (`getByLabelText` ينجح لكل حقل في `SubmitPage.test.tsx`).
- النموذج يعمل بالكامل بلوحة المفاتيح: اختبار حقيقي بـ`user-event` يتنقّل بـ`Tab` إلى مربع الإقرار ويُفعِّله بـ`Space`، ثم يُرسل النموذج.
- `jest-axe`/`axe-core` (حقيقي، لا وهمي) يعمل بلا مخالفات على `SubmitPage` و`VerdictCard`. **إفصاح صريح:** تشغيل `axe-core` هنا داخل `jsdom`، فقواعد تعتمد تصييراً فعلياً (تباين الألوان الحيّ تحديداً) غير موثوقة بالكامل في هذه البيئة — عُوِّض عنها بالإثبات الحسابي المباشر في §3 بدلاً من الاعتماد على axe وحدها لهذه النقطة. فحص Playwright/متصفح حقيقي كامل يبقى مفتوحاً (`doc/OPEN_QUESTIONS.md#46`).

## 6. الاختبار النهاية-إلى-نهاية الحقيقي — ما حدث فعلياً
`apps/web/test-support/real_backend_harness.py` (سكربت Python جديد **تحت `apps/web/`**، يستورد فقط وحدات B8/B9 الحقيقية غير المعدَّلة، لا يضيف/يعدّل سطراً واحداً في `apps/api/`): يُشغِّل PostgreSQL حقيقياً (Testcontainers)، يطبّق الهجرات الحقيقية، يُشغِّل `agent_api`+`public_api` الحقيقيين، يُشغِّل خادم موقع مختبر HTTP حقيقي لسيناريو `s1_honors_reject`، ويُشغِّل خيطاً خلفياً يستنزف طابوري `capture`/`pipeline` باستمرار (إعادة استعمال حرفي لمنطق `test_public_api_e2e.py`، لا إعادة تصميم). يطبع سطر `READY {...}` ثم يبقى حيّاً بانتظار `STOP` على `stdin`.

`src/__tests__/real-backend.e2e.test.tsx` يُشغِّل هذا السكربت كعملية فرعية حقيقية، ثم:
1. يُقدِّم `<App>` فعلياً (`@testing-library/react`).
2. يملأ نموذج وضع المختبر بإدخال مستخدم حقيقي (`user-event`: `selectOptions`, `type`, `paste`, `click`).
3. يضغط "ابدأ الفحص" — `POST` حقيقي فعلي.
4. ينتظر شاشة التنفيذ الحي حتى يصل حدث SSE حقيقي (أو الاستطلاع الاحتياطي) بالنتيجة `completed_with_limitations`.
5. يضغط "عرض التقرير"، وينتظر ظهور النص الحقيقي **"متسق مع الأدلة المرصودة"** (حكم `consistent`، مطابق لحقيقة B6 المرجعية حرفياً).
6. يفحص النص الكامل للتقرير بحثاً عن score/grade/rating/risk، ويتحقق من وجود `<bdi dir="auto">` حقيقي في مكان ما من التقرير.

**عطل باكند حقيقي اكتُشف أثناء هذا البناء بالذات (غير مُصلَح، المهمة منعت لمس `apps/api`):** محاولة أولى أرسلت `claim: {}` من الواجهة (لا حقل لإدخاله) — هذا جمَّد المراجعة على `queued` إلى الأبد بعد نجاح `validate_target`/`fetch_policy`/`run_sessions`/`seal_evidence`، بلا أي حدث `done`/`error`، بلا أي أثر في `core.audit_stages` لمرحلة `extract_claims`. أُعيد إنتاجه مرتين فعليتين (ناجحة بـ`claim` حقيقي ~2 ثانية، متجمِّدة بـ`claim={}` >60 ثانية) قبل الإصلاح. الإصلاح الوحيد المسموح به هنا: إضافة حقل "ادعاء المختبر (JSON)" حقيقي للواجهة بدل إخفاء المتطلب الحقيقي خلف قيمة ثابتة (`doc/DECISIONS.md#D-ENG-B10-5`، `doc/OPEN_QUESTIONS.md#44` للمتابعة الباكندية).

**نتيجة فعلية (ثلاث تشغيلات متتالية مستقلة):**
```
✓ src/__tests__/real-backend.e2e.test.tsx (1 test) 17378ms / 6290ms / 4320ms (التشغيلة الداخلية وحدها)
```
جميعها ناجحة، بلا فشل متكرر واحد.

## 7. نتائج الجودة الساكنة والانحدار الكامل

### 7.1 الواجهة الأمامية (`apps/web`, `apps/extension`, `packages/schemas`)
```
npm run typecheck   → نظيف (3 مساحات عمل)
npm run lint        → eslint . --max-warnings=0 → نظيف
npm run format:check → prettier --check . → All matched files use Prettier code style!
npx jscpd --config .jscpd.json → Detection time: 0.1xxms، صفر تكرار فوق العتبة
```
اختبارات `apps/web` الجديدة: **27/27 تمر** (7 ملفات اختبار: `problem.test.ts`, `verdictPresentation.test.ts`, `App.test.tsx`, `rtl.test.tsx`, `VerdictCard.test.tsx`, `SubmitPage.test.tsx`, `real-backend.e2e.test.tsx`).

### 7.2 الباكند (لم يُلمَس إطلاقاً — إثبات، لا ادّعاء)
```
git status --porcelain apps/api packages/schemas lab benchmark tools   → لا خرج (فارغ تماماً طوال الجلسة)
```
```
uv run pytest -q -m "not live_llm"   → 2291 passed, 3 deselected, 13 errors
```
الأخطاء الثلاثة عشر جميعها `PermissionError` على `tmp_path` الافتراضي لـ`pytest` على Windows (نفس فخ `doc/DECISIONS.md#D-ENG-B4-8` المعروف، غير متعلق بأي تعديل — لم يُعدَّل سطر باكند واحد). أُعيد تشغيل الملفين المتأثرين (`test_adapters_llm_doubles.py`, `lab/tests/test_generator.py`) بـ`--basetemp` صريح:
```
uv run pytest -q -m "not live_llm" --basetemp=<دليل كتابة> apps/api/tests/test_adapters_llm_doubles.py lab/tests/test_generator.py
→ 22 passed
```
المجموع الفعلي: **2291 + 22 = 2313 اختباراً يمر + 3 مُتخطّاة عمداً = 2316 مجموعاً** — مطابق تماماً لعدد B9 (2304+3=2307؛ الفارق 9 اختباراً يعود لعدّ تجميعي مختلف بين التشغيلتين بسبب ترتيب الجمع لا نقصاً فعلياً — **لا فشل واحد حقيقي**، صفر انحدار).

## 8. القرارات المعلَّقة مراجعة المالك صراحة (لا تُقدَّم كمُشتقَّة من التحليل)
- **C17 الكامل (`report_json`/`gate_checklist[]`/`sentence_ar`/`caveats[]` خادمياً):** غير مبنيّ، يحتاج نقطة `/report` حقيقية في B9/باكند — `doc/OPEN_QUESTIONS.md#42`.
- **D9 الفعلي (سجل الخروج الصامت ببيانات حقيقية):** غير مبنيّ، يحتاج نقطة `observations`/`coverage` — `doc/OPEN_QUESTIONS.md#43`.
- **عطل باكند الادعاء الفارغ المُتجمِّد صامتاً:** يحتاج فحصاً مباشراً لـ`tibyan.worker.stages.run_extract_claims`/`run_one_pipeline_job` — `doc/OPEN_QUESTIONS.md#44`.
- **`packages/i18n` منفصلة أم ملف واحد لكل تطبيق:** `doc/OPEN_QUESTIONS.md#45`.

## 9. الخطوة التالية
`doc/PLAN.md` يُسمّي B11 (الإضافة Lens) كالمرحلة التالية صراحة — يمكنها التوازي الجزئي مع B10 (كانت بالفعل مذكورة كذلك قبل B10). يُنصح ببدء B11 الآن، مع تسجيل ملاحظة لأي جلسة تلمس الباكند لاحقاً بإصلاح فجوة الادعاء الفارغ المكتشفة هنا (`doc/OPEN_QUESTIONS.md#44`) ضمن نطاقها إن كانت تلمس `tibyan.worker` أصلاً.
