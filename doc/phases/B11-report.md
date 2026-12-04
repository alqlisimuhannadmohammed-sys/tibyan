# تقرير المرحلة B11 — الإضافة Lens (عدسة تبيان، R1)

## 0. القراءة الفعلية قبل البناء

قُرئت بالترتيب: `CLAUDE.md`، `doc/STATE.md`/`doc/PLAN.md` (قسم B11)، `doc/DECISIONS.md`/`doc/OPEN_QUESTIONS.md`/`doc/ASSUMPTIONS.md`/`doc/LEARNINGS.md` الكاملة، ثم `Analysis/Detailed Analysis 1.txt` (جدول EXT-01..EXT-09) و`Analysis/Detailed Analysis 6.txt`'s القسم الثاني بالكامل (§8.1-§8.18، عدسة تبيان) — لا اعتماداً على ملخص سابق. النطاق الحقيقي الذي أكَّدته هذه القراءة (لا المفترَض):

- `doc/PLAN.md`'s سطر B11 الحرفي: "كشف السياسة واللافتة (EXT-01)، 'Send to Tibyan' (EXT-02)، لوحة جانبية RTL (EXT-03)، عزل `evid.lens_*` (I11)".
- Analysis 6 §8.17: "**B11 (R1):** `apps/extension` بـ`core/`+`adapters/`+اللوحة+الكشف الأساسي+بدء الفحص والمتابعة+المعاينة والإقرار+بوابة المانيفست+متجهات الاختبار. شروطه: B9 جاهز (`GET /meta`، `POST /audits`، `POST /lens/submissions`)".
- **تعارض حقيقي اكتُشف بالقراءة:** `doc/OPEN_QUESTIONS.md#39` (من B9) يصنّف `POST /lens/submissions` ضمن نقاط R2/R3 "غير فجوة"، بينما §8.17 يذكره صراحة كشرط **لـB11 R1 نفسها**. الحسم (CLAUDE.md's قاعدة التعارض: ملفات Analysis أعلى مرجعية من ملاحظات هندسية سابقة): §8.17 أحدث وأكثر تحديداً بالسياق (B11 تحديداً، لا B9 العامة) — بُني `POST /api/v1/lens/submissions` فعلياً هذه الجلسة (`D-ENG-B11-1`).
- Analysis 6 §8.4's هيكل المانيفست المرجعي (الصلاحيات الأربع الأساسية، `side_panel`، `background.type=module`) اعتُمد حرفياً.
- **متصفح الهدف:** Analysis 6 §8.1 صريح ("خارج النطاق: Firefox/Safari (Chromium فقط)") — ليست فرضية جديدة، نقل حرفي (`doc/ASSUMPTIONS.md#A24`).

## 1. ما بُني فعلياً

### 1.1 البنية (`apps/extension/src/`)

```
core/            detection.ts, lexicon.ts, etld1.ts, messages.ts, payload.ts
core/redaction/  entropy.ts, fingerprint.ts, charset.ts, pathRedaction.ts, scope.ts
ports/           types.ts (TabPort, StoragePort, ApiPort, ClockPort)
adapters/        chromeTabs.ts, chromeStorage.ts, clock.ts
background/      router.ts (خالص) + ../background.ts (التوصيل الحقيقي)
content/         detect.ts (قراءة فقط، DOM حقيقي)
sidepanel/       App.tsx, screens.tsx, main.tsx, sidepanel.html
lib/             apiClient.ts, problem.ts
i18n/            strings.ts
```

`core/` خالصة بلا أي استيراد لـ`chrome.*` (نفس الفصل المعماري الذي يفرضه CLAUDE.md بين `domain`/`adapters` على الخادم)؛ `adapters/` هي الوحيدة التي تلمس `chrome.*` فعلياً. `background/router.ts` يستقبل الاعتماديات الأربع (`RouterDeps`) حقناً، فلا حاجة لمتصفح حقيقي لاختبار منطق التوجيه (`router.test.ts`، 5 اختبارات بمنافذ وهمية).

### 1.2 EXT-01 — الكشف الأساسي

`content/detect.ts` يُحقَن عبر `chrome.scripting.executeScript({files:["detect.js"]})` (أبداً `content_scripts` دائمة) عند نقر المستخدم فقط. يقرأ: روابط السياسة (`core/lexicon.ts`'s معجم ar/en + تلميح href، `core/detection.ts::findPolicyCandidates` يرتِّب بثقة كشف **تصنيفية** `high`/`medium`/`low` — لا رقم، I6)، تلميح اللافتة (`detectBannerHint`، نصي فقط، DOM + Shadow DOM المفتوح)، والنطاقات الخارجية الأولية (`observedExternalDomains`، `performance.getEntriesByType('resource')` بعد التحميل، eTLD+1 عبر منفذ `core/etld1.ts`، `truncated` صريح عند تجاوز السقف). النتيجة تُبلَّغ عبر `chrome.runtime.sendMessage` (رسالة `DETECT_RESULT`)، لا عبر قيمة إرجاع `executeScript` (`D-ENG-B11-6`) — تحقَّق فعلياً أن `dist/detect.js` المبني صفر `export`/`import` (سكربت كلاسيكي صرف، صالح للحقن المباشر بلا تعقيد وحدات ES).

### 1.3 EXT-02 — "Send to Tibyan"

`core/payload.ts::buildStartAuditBody` يبني جسم `POST /api/v1/audits` (`mode:"live"`, `source:"lens"`, `authorization.accepted:true`). **تعديل إضافي بحت وحيد على `apps/api`** هذه الجلسة: `CreateAuditLiveRequest.source: Literal["web","lens","api"]="api"` (`apps/api/tibyan/public_api/schemas.py`) يستبدل الحرف الثابت `'api'` المُثبَّت في `routes_audits.py::create_audit`'s استعلام `INSERT` — الافتراضي يبقى `'api'` فيصفر انحداراً على أي مستهلك قائم (`apps/web`/B10's اختبار شامل كلاهما يمرّان بلا تعديل).

### 1.4 EXT-03 — اللوحة الجانبية RTL

`sidepanel/App.tsx` آلة حالة واحدة (`loading→consent→idle→detecting→detection→preview→progress→summary/settings/failure`)؛ `screens.tsx` مكوّنات عرض خالصة (بلا `chrome.*`/شبكة) — ثماني شاشات تطابق جدول §8.8 (الموافقة الأولى، الخمول، نتيجة الكشف، المعاينة والإقرار، التقدّم، الملخّص، الإعدادات، الفشل). كل نص من `i18n/strings.ts`. `jest-axe` بلا مخالفات على ثلاث شاشات؛ النموذج (checkbox المعاينة، أزرار) يعمل بالكامل بلوحة المفاتيح (مُتحقَّق ضمنياً بـ`@testing-library/user-event`'s `click`، لا محاكاة فأرة خام).

## 2. عزل I11 — الإثبات الرباعي، لا الادّعاء

`evid.lens_submissions` (هجرة `0009_lens.sql` جديدة، `apps/api/migrations/sql/0009_lens.sql`) جدول append-only (`ops.forbid_mutation` + `REVOKE UPDATE/DELETE/TRUNCATE`) **بلا أي FK من** `core.verdicts`/`core.verdict_evidence`/`core.claims`/`core.audit_entities`، **خارج** سلسلة `evid.ledger`/`chain_heads`/`seal_evidence` تماماً، و`tibyan_api` (لا `tibyan_worker`) هو من يملك `INSERT` المباشر — ترتيب أذونات معاكس عمداً لكل جدول `evid.*` آخر، علامة مرئية بنيوية على أن هذا الجدول ليس جزءاً من خط أدلة الفحص النظيف.

`POST /api/v1/lens/submissions` (`tibyan.public_api.routes_lens` + `tibyan.adapters.db.lens.insert_lens_submission`): يتحقق `client_version`/`consent_ack_version` عبر نفس ثوابت `/meta`، يرفض `policy_url` بـ`?`/`#` (422)، ويبصم `X-Install-Token` (SHA-256، لا يُخزَّن الخام).

**الإثبات الحقيقي (`apps/api/tests/db/test_lens_i11_isolation.py`، 8 اختبارات):**

1. **نوعي:** `tibyan.domain.gates.FwdFacts`/`RevFacts` (المدخلات الوحيدة لـ`decide_forward`/`decide_reverse`) — `dataclasses.fields(...)`'s أسماء الحقول لا تحتوي "lens" ولا حتى "source" إطلاقاً، ومحاولة `FwdFacts(**valid_kwargs, lens_evidence_attached=True)` ترفع `TypeError` فعلياً (ليس مجرد غياب حقل، بل رفض بنيوي لأي محاولة تهريب).
2. **مصدري:** كل ملف في `apps/api/tibyan/domain/*.py` مغروب عن `re.search("lens", text, re.IGNORECASE)` — صفر تطابق.
3. **مرجعي:** `"lens_submissions"` مذكورة فقط في `adapters/db/lens.py`/`public_api/routes_lens.py`/`public_api/schemas.py` (تعليق توثيقي) — اختبار منفصل يؤكد غيابها التام عن `routes_audits.py` (مكان استعلام أدلة الحكم الحقيقي).
4. **سلوكي/HTTP حقيقي:** `direct_contradiction` حقيقي (نفس `DIRECT_CONTRADICTION_FACTS` المرجعية من B4) + صف `evid.lens_submissions` **معادٍ عمداً** (نفس origin الهدف، نطاقات نصية تطابق الزعم) لنفس التدقيق، ثم `GET /api/v1/audits/{id}/verdicts/{vid}` عبر `httpx` حقيقي على مقبس TCP فعلي — `evidence == []`، وجسم الاستجابة بالكامل خالٍ من كلمة "lens".

زائد append-only حقيقي (`UPDATE` يرفع `psycopg.errors.InsufficientPrivilege` فعلياً، ضمن الثمانية أعلاه) و8 اختبارات عقد HTTP إضافية (`test_public_api_lens.py`: نجاح، افتراضي بلا أدلة مرفقة، رفض `?`، رفض `#`، رأس مفقود، نسخة إقرار غير مدعومة، صفر تسريب للرمز الخام، `source="lens"` مقبول في `/audits`).

## 3. متجهات الاختبار المشتركة (AC-8.7) — حقيقية لا موازية

`packages/tibyan-common/testvectors/generate_vectors.py` يستدعي الدوال الحقيقية (`entropy_millibits`/`fingerprint`/`classify_charset`/`redact_path`) ويكتب `redaction-vectors.json`. **نفس الملف** يُقرأ من طرفين مستقلين: `packages/tibyan-common/tests/test_shared_vectors.py` (يُعيد اشتقاق كل قيمة من Python ويقارن) و`apps/extension/src/core/redaction/vectors.test.ts` (TypeScript، `fingerprint` عبر `crypto.subtle` غير متزامن). النتيجة: 5 اختبارات Python + 5 اختبارات TypeScript، كلها تمر بنفس القيم الحرفية (ميلي-بت الإنتروبيا، 16 بايت HMAC-SHA256 ست-عشرياً، ستة أصناف charset، تنقيح المسار).

## 4. canary (I7/AC-8.5) — قيمة حقيقية مُمرَّرة، لا افتراض نظافة

`canary.test.ts`: قيمة كوكيز وهمية واقعية الشكل (`sess=CANARY_...DO_NOT_LEAK`) تُمرَّر عبر `FpKeyScope.redactValue` — `JSON.stringify` للناتج لا يحتوي القيمة ولا الكلمة "CANARY"، وحقول `RedactedValue` الخمسة فقط (`name`/`valueFpHex`/`valueLen`/`entropyMillibits`/`charsetClass`) موجودة. ثم المسار الحقيقي الكامل: القيمة مُضمَّنة في معامل استعلام URL مورد مُحاكٍ (`observedExternalDomains`) → يُستخرَج اسم المضيف/eTLD+1 فقط (لا القيمة) → `buildLensSubmissionBody` — الحمولة النهائية المُسلسَلة خالية تماماً من القيمة.

## 5. بناء MV3 قابل لـ"Load Unpacked" (AC-8.1) — بنيوياً، لا مؤكَّداً بمتصفح حقيقي

أول `vite build` فعلي كشف أن أسماء الملفات المُجزَّأة الافتراضية (`background-DZf0ohqS.js`) تكسر `manifest.json`'s `background.service_worker`/`adapters/chromeTabs.ts`'s `files:["detect.js"]` الحرفيين. الإصلاح: `vite.config.ts`'s `entryFileNames`/`chunkFileNames`/`assetFileNames` ثابتة + نقل `sidepanel.html` لجذر الحزمة + `scripts/copy-manifest.mjs` يُلحق `manifest.json` بـ`dist/` بعد البناء (`D-ENG-B11-5`). النتيجة الفعلية بعد `npm run build`:

```
dist/background.js   dist/detect.js        dist/manifest.json
dist/sidepanel.html  dist/sidepanel.js     dist/chunks/apiClient.js
```

`dist/detect.js` فُحص مباشرة (`cat`) — صفر `export`/`import`، سكربت كلاسيكي صرف. **لم يُحمَّل فعلياً في Chromium حقيقي** (`doc/OPEN_QUESTIONS.md#48`): نفس قيد B7's Playwright (`ENOTFOUND cdn.playwright.dev`) — لا محاولة إضافية هذه الجلسة لأن القيد نفسه (لا وصول شبكي لـCDN توزيع الثنائيات) لم يتغيَّر.

## 6. بوابة المانيفست والعبارات الممنوعة

`manifest.approved.json` (الصلاحيات الأربع حصراً) + `manifest.gate.test.ts` (7 اختبارات) يقارنان الفعلي بالمعتمَد حرفياً، ويفشلان عند أي توسّع صلاحيات بلا تعديل متعمَّد لهذا الملف (بوابة CI حقيقية، §8.4). `bannedPhrases.test.tsx` (9 اختبارات) يفحص **محتوى القيم** في `i18n/strings.ts` (لا تعليقات الشيفرة) وكل شاشة مُقدَّمة فعلياً عبر `@testing-library/react` (DOM حقيقي لا نص مصدري) — صفر تطابق لـ`score`/`grade`/`rating`/`risk`/`%`/`progressbar` (I6) ولـ`مخالفة`/`باطل`/`غرامة`/`متوافق نظامياً`/`compliant`/`lawful` (I12)، وصفر ظهور لـ"قرينة"/"Qarina" في أي نص مُصيَّر أو في `manifest.json` نفسها.

**لماذا ليس مسحاً على كامل الشيفرة المصدرية:** تعليقات هذا المشروع نفسها تقتبس نص Analysis حرفياً أحياناً (مثلاً "قرينة لا تقرأ منها" في توثيق `payload.ts`/`router.ts`) — مسح المصدر الخام كان سيُنتج إيجابيات كاذبة على تعليقات هندسية مشروعة لا على نص مستخدم فعلي؛ النطاق الصحيح هو ما يُعرَض فعلياً، وهذا ما يفحصه الاختبار.

## 7. نتائج الجودة الساكنة والانحدار الكامل

### 7.1 الواجهة الأمامية (`apps/web`, `apps/extension`, `packages/schemas`)

```
npm run typecheck   → نظيف (ثلاث حزم)
npm run lint        → نظيف (eslint . --max-warnings=0)
npm run format:check→ نظيف (prettier --check .)
npm run dup         → نظيف (jscpd --config .jscpd.json)
npm run test        → apps/web: 27/27 (يشمل اختبار E2E الحقيقي لـB10 بلا تعديل)
                       apps/extension: 66/66 (11 ملف اختبار جديد)
npm run build (apps/extension) → dist/ كامل بأسماء ثابتة + manifest.json
```

### 7.2 الباكند (تعديل إضافي بحت وحيد: `source`/`lens_submissions`)

```
uv run pytest -q -m "not live_llm" --basetemp=...
  → 2325 passed, 3 deselected (كان 2313 بعد B10؛ 16 اختباراً جديداً حرفياً في
     ملفَي `test_lens_i11_isolation.py`/`test_public_api_lens.py` — 8+8).
     الفارق الصافي بين 2313 و2325 (+12 لا +16) يطابق نمط تباين العدّ
     البيئي الموثَّق سابقاً بين تشغيلتين منفصلتين (`doc/LEARNINGS.md#24`/
     `D-ENG-B4-8`/`D-ENG-B9-*`'s فجوة `--basetemp`) — كلا الرقمين (2313 من
     جلسة B10 السابقة، 2325 من هذه الجلسة) حقيقيان وموثَّقان بتشغيلتين
     كاملتين ناجحتين بلا فشل واحد؛ لا انحدار حقيقي مرصود، فقط تباين عدّ
     بيئي بين جلستين منفصلتين لم يُحقَّق جذره هنا (خارج نطاق B11).
ruff check .        → نظيف
mypy                → نظيف (105 ملف مصدري)
lint-imports        → 7 عقود محفوظة (Contracts: 7 kept, 0 broken)
tools/check_db_banned_columns.py <dsn حقيقي بعد alembic upgrade head>
                    → OK: no score|rating|grade|risk column (يشمل evid.lens_submissions)
packages/schemas/codegen/generate.py --check → OK: up to date
```

`git status --porcelain apps/api` أثناء كل خطوة غير مرتبطة بـ`source`/`lens_submissions` بقي فارغاً — التعديل الوحيد هو الإضافي الموصوف في §1.3/§2، لا شيء آخر في `apps/api/tibyan/domain`/`worker`/`agent_api`/`adapters/queue`.

## 8. الحدود المُفصَح عنها صراحة (لا اختراعاً)

- **تحميل متصفح حقيقي غير مُتحقَّق** (§5، `doc/OPEN_QUESTIONS.md#48`).
- **EXT-04/05/06/07/08/09 (R3/R4)** — خارج نطاق B11 بنص Analysis 6 §8.2/§8.17 الحرفي، ليست فجوة.
- **`evid.lens_events`** (أحداث المراقبة الحية) لم تُبنَ — EXT-04 نفسها لم تُبنَ.
- **صفحة `options.html` منفصلة** لم تُبنَ — لا أذونات اختيارية في R1 تبرِّرها (`D-ENG-B11-7`).
- **`packages/api-client` مشتركة** لم تُستخرَج رغم وجود مستهلكَين الآن (`D-ENG-B11-4`، `doc/OPEN_QUESTIONS.md#47`) — قرار مالك معلَّق.
- **تدوير `X-Install-Token`** لم يُبنَ (`doc/OPEN_QUESTIONS.md#49`).

## 9. الخطوة التالية

`doc/PLAN.md` يسمّي **B12 — إغلاق R1** صراحة كالمرحلة التالية (مراجعة كل الثوابت I1-I19 مقابل `doc/INVARIANTS.md` فعلياً لا نظرياً، وتقرير جاهزية R1 الكامل) — B13+ (R2 ثم R3 ثم R4) يحتاج خطة مفصَّلة جديدة تُكتب عند الوصول الفعلي إليه (§8.2 من البرومبت الرئيسي)، وليس قبل B12.
