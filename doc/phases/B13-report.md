# B13-report.md — تغطية الأدلة (Evidence Coverage، EVD-07)، أول مرحلة من R2

**التاريخ:** 2026-11-20. **التبعية:** B3 (جدول `core.coverage`) + B8/B9 (بيانات `core.verdicts`/`evid.events` الحقيقية). **السياق:** المالك وافق صراحة على المتابعة من R1 (مغلقة B0-B12b) إلى R2. نطاق R2 الكامل وتقسيمه لمراحل موثَّق في `doc/phases/R2-SCOPE.md` — هذا التقرير يغطي **المرحلة الأولى فقط** (B13).

## 1. لماذا EVD-07 أولاً

راجع `doc/phases/R2-SCOPE.md#2` للمنطق الكامل. خلاصة: من بين كامل كتالوج R2 (POL/BEH/ENT/CON/MAT/EVD/REG/AI/WEB/EXT/LAB/SEC-OPS)، تغطية الأدلة هي البند الوحيد بلا أي نقطة توقف تحجبه (لا LLM فعّال، لا Chromium حقيقي، لا قرار ترخيص بيانات معلَّق)، وله جدول قاعدة بيانات جاهز منذ B3 بلا كاتب حتى اليوم (`doc/OPEN_QUESTIONS.md#43`)، وصيغه الرياضية موثَّقة حرفياً وبلا غموض في Analysis 5 §6.12.

## 2. ما بُني فعلياً

### 2.1 `tibyan.domain.coverage` (دالة نقية، `apps/api/tibyan/domain/coverage.py`)
نسخ حرفي لصيغ §6.12.1/.2/.3 النهائية:
- `compute_claim_coverage`: `tested/n_AB` لكل فئة A/B + صف إجمالي، فئتا C/D مُفصحتان في `detail` لا مُحتسبتان (I13).
- `compute_event_coverage`: نطاقا `all`/`zero_action`، استبعاد `client_blocked`/`payload_blocked`، بسط = أحداث بثقة `documented+`.
- `compute_identity_coverage`: نطاقان، عدّ نطاقات eTLD+1 متمايزة لا أحداثاً، + توزيع بالثقة بلا نسب.
- `CoverageRow.__post_init__` يرفض `num > den` أو قيماً سالبة (يطابق قيد `fraction_valid` في `core.coverage` نفسه).
- لا I/O، لا عشوائية، لا ساعة — يخضع لعقد `domain-is-pure` (`import-linter`) كأي ملف آخر في `domain/`.

### 2.2 الكاتب (`tibyan.worker.stages._compute_and_insert_coverage`)
يُستدعى من `run_build_graph` بعد بناء عقد/حواف الرسم البياني مباشرة (أي بعد البوابة، كما ينص §6.12.4 حرفياً). يقرأ:
- `core.claims.verifiability` + `core.verdicts.verdict` (اتجاه `forward` فقط) لكل ادعاء.
- `evid.events` (`target_etld1`, `in_zero_window`, `payload_status`, `client_blocked`) + `core.audit_entities.confidence` المرتبط بنفس `etld1`.
ثم يكتب 7 صفوف عبر `compute_all_coverage` بـ`INSERT ... ON CONFLICT (audit_id, metric, scope, COALESCE(verif_class,'-')) DO NOTHING` (احترام `coverage_uq` الموجود منذ B3، و`apply_stage_once`'s عزل التكرار على مستوى المرحلة نفسها).

### 2.3 نقطة API (`GET /api/v1/audits/{id}/coverage`)
`routes_audits.py::get_coverage` + `schemas.py::CoverageOut`/`CoverageRowOut`. يرجع 404 (`NotFoundError`) إن لم توجد صفوف (قبل `build_graph`، أو مراجعة فشلت فشلاً حرجاً قبله) — لا `rows: []` كبديل مُضلِّل عن "لم يُحسَب بعد". `AuditLinks.coverage` حقل جديد (نمط `AuditLinks.report` من B12b نفسه).

### 2.4 عميل الويب
`apps/web/src/lib/api.ts::getCoverage` + أنواع `CoverageOut`/`CoverageRowOut` في `api-types.ts`. **لا مكوّن واجهة يستهلكها بعد** — قرار نطاق صريح (نمط B9→B10: بناء سطح API أولاً، ثم الواجهة في مرحلة منفصلة لاحقة)، مُسجَّل في `doc/OPEN_QUESTIONS.md#55`.

## 3. الفجوات المُفصَح عنها صراحة (لا اختراعاً، لا إخفاءً)

| الفجوة | السبب | أين تُسجَّل |
|---|---|---|
| استبعادا `from_challenge_page`/`CONSENT_RECORD` غير مُطبَّقين | يحتاجان BEH-11 (جدار آلي، Chromium) و`identifier_findings.identifier_class` حقيقي (لا بناء بعد) | `doc/OPEN_QUESTIONS.md#53`، `doc/DECISIONS.md#D-ENG-B13-3` |
| `is_first_party` تبسيط eTLD+1، لا `party_relation` حقيقي (لا يكتشف CNAME-cloaking) | نفس تبسيط `run_enrich_entities` الموروث من B7/B8، لا تصنيف حقيقي مبنيّ | `doc/OPEN_QUESTIONS.md#54`، `doc/DECISIONS.md#D-ENG-B13-2` |
| لا عرض واجهة مستخدم لـ`/coverage` | نطاق B13 ضيّق عمداً | `doc/OPEN_QUESTIONS.md#55` |

## 4. الانحدار الكامل (كل رقم أُعيد تشغيله فعلياً اليوم، لا منقولاً من ذاكرة)

```
$ PYTHONUTF8=1 uv run pytest -q -m "not live_llm" --basetemp=.pytest-tmp
2350 passed, 3 deselected, 1 warning in 95.34s
```
(كانت 2330 يمر + 3 مُتخطّاة بعد B12b؛ +20 بالضبط = 14 `test_domain_coverage.py` + 6 `test_invariants.py` الجديدة. صفر انحدار.)

```
$ uv run ruff check .            → All checks passed!
$ uv run mypy                    → Success: no issues found in 108 source files
$ PYTHONUTF8=1 uv run lint-imports → Contracts: 7 kept, 0 broken.
$ uv run python packages/schemas/codegen/generate.py --check → OK: generated schema files are up to date.
```

```
$ npm run typecheck   → @tibyan/web, @tibyan/extension, @tibyan/schemas: كلها بلا أخطاء
$ npm run lint        → (بعد إصلاح eslint.config.js، راجع §5) نظيف بالكامل
$ npm run format:check → All matched files use Prettier code style!
$ npx jscpd --config .jscpd.json → exit 0، صفر تكرار فوق العتبة
```

```
$ npm run test --workspace=apps/web       → 7 files, 27 passed (27)
$ npm run test --workspace=apps/extension → 11 files, 66 passed (66)
```

```
$ uv run python tools/check_db_banned_columns.py "postgresql://tibyan:***@127.0.0.1:5433/tibyan"
OK: no score|rating|grade|risk column in ref, core, evid, ops (real information_schema scan).
```
(ملاحظة بيئية حقيقية: نفس الأمر بـ`localhost` بدل `127.0.0.1` يتجمَّد بصمت >30 ثانية على هذه الآلة — سلوك Windows+Docker Desktop معروف، `doc/LEARNINGS.md#55`. لا علاقة له بالتطبيق نفسه.)

**الخلاصة الرقمية: 2350 اختباراً خلفياً + 27 ويب + 66 إضافة = 2443 اختباراً حقيقياً يمر، صفر انحدار عن B12b (2330+27+66=2423)، +20 اختباراً جديداً بالضبط.**

## 5. إصلاح جانبي حقيقي مكتشَف أثناء هذه الجلسة (خارج نطاق B13 الأصلي، لكن وُجد بالتشغيل الفعلي لا بالقراءة)

`npm run lint`/`npm run format:check` فشلا فعلياً عند أول تشغيل حقيقي اليوم على `apps/extension/scripts/verify-extension-load.mjs` (أُضيف في B12b): 16 خطأ `no-undef` (globals Node: `fetch`/`setTimeout`/`console`/`process`/`clearTimeout`، + `chrome` — غير معرَّفة من منظور ESLint لملف `.mjs` عادي). هذا يعني أن ادّعاء STATE.md's B12b "`npm lint`... نظيفة" لم يكن مؤكَّداً بتشغيل فعلي كامل شمل هذا الملف. أُصلح بإضافة بلوك `languageOptions.globals` (`globals.node` + `chrome: "readonly"`) لمسار `**/scripts/**/*.mjs` في `eslint.config.js`، ثم `npx prettier --write` على الملف نفسه. مُسجَّل في `doc/DECISIONS.md#D-ENG-B13-4` و`doc/OPEN_QUESTIONS.md#56` (سؤال منهجي: هل بقية "نظيف" في تقارير سابقة أُعيد تشغيلها فعلياً دائماً؟ لم يُراجَع بالكامل هنا).

## 6. فحص أمني (I6/I7/I12) على الفرق الفعلي

- `git diff` كامل (backend+web) مُفحوص نصياً لـ`score|rating|grade|risk`: الظهورات الوحيدة في أسماء متغيّرات اختبار (`for banned in ('"score"', ...)`) ودوكسترنغ وصفي ("never a percentage or a score") — لا حقل/عمود/قيمة فعلية.
- `core.coverage.num`/`den` كسور صريحة، `fraction_valid`/`claim_scope` CHECK حقيقيان (مُختبَران: `test_coverage_fraction_valid_rejects_num_greater_than_den`, `test_coverage_claim_scope_rejects_claim_metric_with_zero_action_scope`).
- فحص مباشر لمفاتيح `tools.txt.txt` الثلاثة (بادئات `sk-`/`xai-`/`AIza`) على كل ملف جديد/مُعدَّل: صفر تطابق.
- `core.coverage` يحمل `forbid_mutation` (I9) — مُختبَر فعلياً (`test_coverage_is_append_only`، يرفع `InsufficientPrivilege` حقيقياً عند محاولة `UPDATE`).

## 7. ملخص الحالة بعد B13

R2 بدأت رسمياً بمرحلة أولى ضيّقة النطاق، كاملة التحقق، بلا أي ادّعاء زائف. الخطوة التالية الموصى بها: **B14 — سجل الأدلة التفاعلي + حزمة التدقيق** (EVD-02/05/06)، التفصيل الكامل في `doc/phases/R2-SCOPE.md#2`.
