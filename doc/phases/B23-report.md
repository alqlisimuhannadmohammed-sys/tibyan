# B23-report.md — المختبر R2 المتبقي (LAB-02) + SEC-05 + OPS-04

**التاريخ:** 2026-11-20. **الحالة:** ☑ منجزة ومتحقَّقة فعلياً، مع فجوة واحدة مُعاد تأكيدها (لا مُغلَقة، صادقة) — السيناريو الثامن.

## 1. ما كان موجوداً فعلياً قبل هذه الجلسة (تحقَّق منه بالقراءة المباشرة)

- `doc/phases/R2-SCOPE.md`'s صف B23: "المختبر R2 + التشغيل/الأمان — يغطي: LAB-02(الباقي: EX-1 + سيناريو 8), SEC-05, OPS-04 — ◐ مستقل، يمكن تنفيذه مبكراً".
- `doc/phases/B6-report.md` (§5): السيناريو الثامن (`P.STOPS_AFTER_WITHDRAW`) غير قابل للوصول للحكم المثالي `consistent` لأن `ref.predicate_specs` لا يحمل صفاً له؛ الحقيقة المرجعية الصادقة الوحيدة اليوم رفض صريح `PredicateNotSpecifiedError`. `tibyan.adapters.db.taxonomy_seed.PREDICATE_SPECS` (قُرئ مباشرة): لا يزال يحمل أربعة صفوف فقط (`P.NO_ID_TO_RECIPIENT`, `P.NO_CONN_BEFORE_CONSENT`, `P.COOKIE_CATEGORY_DISCLOSED`, `P.NONE_TESTABLE`) — **لم يتغيَّر منذ B3/B6**. `Analysis/Detailed Analysis 4.txt`'s §5.3(هـ) (قُرئ مباشرة): جدوله الحرفي "غير حصرية" ("non-exhaustive by the analysis's own admission") يسمّي فقط هذه الأربعة ضمناً (اتصال/بيانات+مطلق/فئة الكوكي/الباقي)، ولا يذكر `P.STOPS_AFTER_WITHDRAW` بأي قيمة `required_level`/`states_rule` صريحة. `doc/spec/predicate-assignment.md` الموعود لا يزال غير موجود.
- `apps/api/tests/test_domain_gates.py`'s docstring الحرفي (قُرئ مباشرة): "`EX-1`'s full cross-product (hundreds of thousands of combinations) [is] reserved for a calibration run once hypothesis or a dedicated fuzz budget is available" — أي أن EX-1 الكامل كان مؤجَّلاً صراحة، لا محجوباً بسبب خارجي (لا يحتاج LLM ولا Chromium ولا ترخيص بيانات، حساب دومين بحت).
- `ops.audit_log` و`ops.retention_policies`/`evid.artifact_lifecycle`/`evid.artifacts` (الكل من `0003_evid.sql`/`0005_ops.sql`، بُنيت في B3): **صفر كاتب حقيقي** عبر كل الشيفرة (تحقَّق بـ`grep` مباشر على `apps/api/tibyan` بأكمله) — نفس نمط B13/B14/B16/B17 (جدول موجود منذ B3، بلا مستهلك حتى يأتي الدور).
- `Analysis/Detailed Analysis 1.txt`'s §2.4: SEC-05 = "سياسة حذف HAR الخام"، OPS-04 = "سجل تدقيق داخلي (من فحص ماذا ومتى)" — كلاهما R2.
- `Analysis/Detailed Analysis 3.txt`'s §4.4.2 (قُرئ حرفياً): "ملف HAR المخزَّن هو نسخة منقّحة يبنيها الوكيل. لا يُرفع HAR خام أبداً، وتبقى الخامات في tmpfs وتُمحى بانتهاء المهمة. بذلك تتبسط سياسة SEC-05 لأن ما يُحذف بعد المدة هو النسخة المنقّحة فقط." + §4.5's جدول دورة حياة الأدلة: "`ops.retention_policies` ومهمة `maintenance` تحذف الأجسام وتكتب `artifact_lifecycle(body_deleted)`... القيم الفعلية (المدد) تحسم في المرحلة 9" (ترقيم Analysis الداخلي الخاص، غير مرحلتنا B-series، ولم تُحسم بعد — فجوة خارجية حقيقية، لا تُخترَع هنا).
- `0006_roles_and_grants.sql` (قُرئ بالكامل): لا `tibyan_api` ولا `tibyan_worker` يملكان `INSERT` على `ops.audit_log`، ولا `tibyan_worker` يملك حتى `SELECT` على `ops.retention_policies` (لم يُدرَجا في منح `ops` الكتلي أصلاً) — فجوة صلاحيات حقيقية كانت ستمنع أي كاتب فعلي حتى لو بُني.

## 2. ما بُني فعلياً

### 2.1 السيناريو الثامن — إعادة فحص حقيقية، لا إغلاق مُخترَع

أُعيد فحص الفجوة بالكامل (القسم 1 أعلاه): **لا تزال حقيقية وغير مُغلَقة اليوم**. لا صف `ref.predicate_specs` لـ`P.STOPS_AFTER_WITHDRAW` موجود، ولا تحديد `required_level`/`states_rule` له ورد في أي ملف Analysis مقروء (التحقَّق المباشر من §5.3هـ أعلاه يؤكد أن الجدول الحرفي "غير حصرية" بنص Analysis نفسه، ولا يذكر هذا المحمول بأي قيمة). بناء صف له الآن كان سيكون اختراعاً صريحاً يخالف I3/CLAUDE.md. **القرار:** `lab/tibyan_lab/scenarios/s8_stops_after_withdraw.py` بقي بلا تعديل — الحقيقة المرجعية الصادقة الوحيدة (رفض `PredicateNotSpecifiedError` صريح) لا تزال سارية، ومُعاد تأكيدها بتشغيل حقيقي اليوم (`lab/tests/test_ground_truth_battery.py`، يمر ضمن الانحدار الكامل أدناه). `doc/OPEN_QUESTIONS.md#30`/`#14` حُدِّثا بتاريخ إعادة الفحص بدل تركهما بتاريخ B6/B4 فقط.

### 2.2 EX-1 الكامل (LAB-02 الباقي) — `apps/api/tests/test_domain_gates_ex1.py`

حساب التراكيب الكامل حرفياً كما يسمّيه Analysis 5 §6.15.1 (جودة الاقتباس 3 × المستوى 5 × المطلوب 3 × الكيان 4 × الشرط 2 × الاستثناء 2 × التكرار 3 × الفئة 4 × الغرض 2 × PA 3 × النموذج 3 × العلاقة 4 = **622,080 تركيبة، كل واحدة، لا عيّنة**) ضد `tibyan.domain.gates.decide_forward` الحقيقية غير المعدَّلة، مُتحقَّق منها ضد **مرجع مستقل** (`_oracle()`، إعادة اشتقاق منطقية مكتوبة من الصفر بلا استدعاء/استيراد أي شيء من `gates.py` سوى الأنواع المجمَّدة) — تماماً كما يطلب PT-1 نفسه ("يعاد حسابها من الحقائق بمرجع مستقل مكتوب كجدول إقرار"). يتحقق من PT-1 (السلامة: `direct` ⇒ كل شروط P/D)، PT-5 (`unmet` يطابق بالضبط مجموعة الشروط الفاشلة)، وPT-8 (الفئتان C/D لا تصلان أبداً لـdirect/potential/consistent) — الثلاثة بالضبط التي يسمّيها §6.15.1.

**خريطة الأبعاد الاثني عشر إلى حقول `FwdFacts` قرار هندسي صريح لهذه الجلسة** (موثَّق بالكامل في docstring الملف نفسه، ومُسجَّل `doc/DECISIONS.md#D-ENG-B23-1`): حقول `decide_forward` الأخرى التي لا يسمّيها §6.15.1 كبُعد (`polarity`, `predicate_id`, `quote_verified`, `defeating_vagueness`, `internal_contradiction`, `states_complete`, `indeterminate_reasons`) ثُبِّتت على قيمة واحدة غير شاذة لكل تركيبة — تغطيتها الشاملة موجودة أصلاً في شبكات `test_domain_gates.py` الأخرى لكل ثابت على حدة، ليست مهمة هذا الملف.

**النتيجة الفعلية:** 622,080 تركيبة فُحصت فعلياً في **6.1 ثانية** (`uv run pytest apps/api/tests/test_domain_gates_ex1.py -q -s`)، **صفر خلاف** بين `decide_forward` والمرجع المستقل عبر كل تركيبة — أي خطأ محتمل في أحد التنفيذين (أو كليهما معاً لو تشاركا الخطأ نفسه) لم يظهر لهذا المدى من الفحص. هذا يُغلق `doc/OPEN_QUESTIONS.md#22` فعلياً (لم يعد يحتاج `hypothesis` ولا ميزانية fuzzing مخصَّصة — الحساب دومين بحت، ولا سبب حقيقي بقي لتأجيله).

### 2.3 SEC-05 — `tibyan.domain.retention` + `tibyan.worker.retention` + `tools/run_retention_purge.py`

**ما هو SEC-05 فعلياً** (لا كما قد يُفهَم من اسمه): Analysis 3 §4.4.2 تنص صراحة أن HAR *الخام* لا يُرفع أبداً (يبقى في `tmpfs` العقدة ويُمحى بانتهاء المهمة) — فما تحكمه SEC-05 فعلياً هو **انتهاء صلاحية النسخة المنقّحة المخزَّنة** (`evid.artifacts.kind='har_redacted'`، وبنفس الآلية الأنواع الأربعة الأخرى). بُني:

- `tibyan.domain.retention` (دالة نقية، `artifacts_due_for_purge`): **لا تخترع أي مدّة TTL** — Analysis 3's تعليق المخطط نفسه يقول صراحة أن القيم الفعلية "تحسم في المرحلة 9" (ترقيم Analysis الداخلي، لم تصله الجلسات بعد) — الدالة تستقبل أي صفوف `RetentionPolicy` موجودة فعلاً في `ops.retention_policies` (اليوم: صفر، لا بذرة) وتقرر فقط من `ttl_days`/`now`/`created_at` الفعلي. ثلاثة مسارات إغلاق آمن منفصلة: لا سياسة لهذا النوع، لا `created_at` مسجَّل (`evid.artifacts` نفسها بلا عمود وقت — العمر يُشتق من أول صف `evid.artifact_lifecycle(action='created')`)، أو مُحذوف مسبقاً.
- `tibyan.worker.retention.run_purge_expired_artifacts`: الكاتب الحقيقي — يقرأ `ops.retention_policies`/`evid.artifacts`/`evid.artifact_lifecycle`، يستدعي الدالة النقية، ويكتب `evid.artifact_lifecycle(action='body_deleted')` + صف `ops.audit_log` واحد لكل عملية حذف (SEC-05 وOPS-04 متشابكان هنا عمداً: كل إجراء SEC-05 هو نفسه إدخال سجل تدقيق OPS-04، لا قناة منفصلة غير مُتتبَّعة).
- **لم يُربَط بطابور `maintenance`** (قرار صريح، موثَّق في docstring الوحدة و`doc/DECISIONS.md#D-ENG-B23-2`): اسم طابور `maintenance` موجود في `ops.jobs` منذ B8، لكنه يُستعمَل فقط كعلامة idempotency داخلية (`apply_stage_once`) — لا يوجد عامل حقيقي يسحب منه مهام فعلية بعد (فجوة سابقة منفصلة، لا تُفتَح ولا تُغلَق هنا). بدلاً من ذلك: دالة مباشرة قابلة للاستدعاء، بنفس شكل `ops.purge_audit()` الخاص بـ§4.5.6 — خطوة تشغيلية حقيقية يستدعيها runbook/cron، لا مهمة صامتة في طابور.
- `tools/run_retention_purge.py`: سكربت تشغيل حقيقي (نفس نمط `tools/check_db_banned_columns.py`).
- **هجرة جديدة** `0011_ops_grants_b23.sql`/`.py`: `GRANT INSERT ON ops.audit_log TO tibyan_api, tibyan_worker` + `GRANT SELECT ON ops.retention_policies TO tibyan_worker` — صلاحيات لم تُمنَح قط في B3/0006 لأنه لم يكن هناك كاتب بعد.

**النتيجة الفعلية على خط الأنابيب اليوم: صفر عمليات حذف حقيقية** — ليس عطلاً، بل انعكاس صادق لفجوتين خارجيتين منفصلتين: (أ) `ops.retention_policies` بصفر صفوف (لا مدّة TTL حُسمت بعد)، (ب) `evid.artifacts` نفسها بصفر كاتب حقيقي عبر كل الشيفرة (فجوة سابقة موثَّقة، `doc/OPEN_QUESTIONS.md`، لا تُغلَق هنا). الآلية حقيقية ومُختبَرة بالكامل بقيم اختبار مُدرَجة مباشرة (ليست بذرة إنتاج).

### 2.4 OPS-04 — `tibyan.adapters.db.audit_log.write_audit_log`

الكاتب الحقيقي الأول لـ`ops.audit_log` (موجود منذ B3 بلا كاتب). مُوصَّل بثلاث نقاط حقيقية:
- `POST /api/v1/audits` (إنشاء، `lab` و`live` كلاهما) — `action='audit_created'`.
- `POST /api/v1/audits/{id}/cancel` — `action='audit_canceled'`، فقط عند انتقال حالة فعلي (لا عند استدعاء لا-عملي على مراجعة منتهية مسبقاً — OPS-04 يسجّل انتقالات حقيقية، لا كل طلب وصل).
- `tibyan.worker.retention.run_purge_expired_artifacts` (أعلاه) — `action='artifact_body_deleted'`.

`actor`: `f"user:{user.user_id}"` للمستخدم الموثَّق، أو الحرف الثابت `"anonymous"` صراحة — **لم يُخترَع هوية مستخدم** لمسار `cancel_audit` الذي لا يحمل سياق مصادقة أصلاً اليوم (بساطة مُفصَح عنها، لا عطلاً، `doc/DECISIONS.md#D-ENG-B23-3`).

**النتيجة الفعلية على خط الأنابيب اليوم: صفوف حقيقية غير صفرية** — خلافاً لـREG-01/POL-09 (B16/B17)، كل استدعاء فعلي لـ`POST /audits`/`cancel` ينتج صف `ops.audit_log` حقيقياً فوراً، مُثبَت بثلاثة اختبارات HTTP+PostgreSQL حقيقية.

## 3. ما لم يُبنَ عمداً (مُفصَح عنه، لا اختراعاً)

1. **السيناريو الثامن لا يزال غير قابل للوصول لحكمه المثالي** — فجوة خارجية حقيقية (`#14`/`#30`)، أُعيد تأكيدها اليوم بقراءة مباشرة، لم تُحسم.
2. **صفر عمليات حذف SEC-05 حقيقية** — بانتظار (أ) قرار مالك لمدّة TTL فعلية (خارج صلاحية هذه الجلسة اختراعه)، (ب) كاتب حقيقي لـ`evid.artifacts` نفسها (فجوة منفصلة سابقة).
3. **لا عامل `maintenance` حقيقي يسحب من طابور** — دالة مباشرة فقط، قرار نطاق صريح.
4. **لا تغطية EX-1 لمسار `decide_reverse`** — §6.15.1's الأبعاد الاثنا عشر صراحةً عن `decide_forward` وحده (المطابقة/الربط الأمامي)؛ `decide_reverse` له شبكته الخاصة الأصغر أصلاً في `test_domain_gates.py` (AC-6.4/`test_ac64_reverse_never_produces_anything_but_missing_or_ambiguous`) ولا يُغيَّر هنا.

## 4. اكتشاف كبير غير متوقَّع هذه الجلسة — Chromium حقيقي يعمل الآن في بيئة التنفيذ

**غير مطلوب من B23 نفسها، لكنه يُغيِّر إجابة السؤال الختامي للمهمة** ("هل تبقّت مرحلة R2 غير محجوبة؟"): تحقَّق هذه الجلسة مباشرة (`node` + `playwright@1.49.1` المثبَّتة فعلياً، ثلاث خطوات: إطلاق Chromium headless، تصيير صفحة حقيقية وقراءة محتواها، فتح جلسة CDP حقيقية والتنقل عبرها) — **الثلاثة نجحت بلا خطأ واحد**:
```
executablePath: …\ms-playwright\chromium-1148\chrome-win\chrome.exe
PAGE CONTENT: hello tibyan
UA: …HeadlessChrome/131.0.6778.33…
CDP SESSION OK / NAVIGATION OK / ALL OK
```
هذا يناقض مباشرة ما وثَّقته B12b (`doc/DECISIONS.md#D-ENG-B7-4`): "ثنائي Chromium الناتج يفشل بتشغيله فعلياً... side-by-side configuration is incorrect". **لم يُبنَ أي شيء على هذا الاكتشاف في هذه الجلسة** (خارج نطاق B23 تماماً، ويحتاج جلسة مخصَّصة لبناء التقاط CDP حقيقي كامل لـBEH-04/06/07/08/11 وWEB-06) — فقط التحقق المباشر ذاته. مُسجَّل كـ`doc/DECISIONS.md#D-ENG-B23-4` و`doc/OPEN_QUESTIONS.md` تحديث صريح، ومذكور بالتفصيل في §7 أدناه.

## 5. الانحدار الكامل (كل رقم أُعيد تشغيله فعلياً اليوم)

```
PYTHONUTF8=1 uv run pytest -q -m "not live_llm" --basetemp=<دليل كتابة حقيقي، فخ Windows المعروف D-ENG-B4-8>
  → 2482 passed, 3 deselected (كانت 2452+3 بعد B16/B17 — +30 اختباراً جديداً حقيقياً هذه الجلسة، صفر انحدار)

uv run ruff check .                 → All checks passed!
uv run mypy                         → Success: no issues found in 119 source files
PYTHONUTF8=1 uv run lint-imports    → Contracts: 7 kept, 0 broken
python packages/schemas/codegen/generate.py --check   → OK: up to date
npm run typecheck / lint / format:check   → نظيفة على web/extension/schemas (لم تُمس هذه الجلسة)
npx jscpd --config .jscpd.json      → صفر تكرار مُكتشَف
npm test --workspaces               → web 41/41 (بلا تغيير)، extension 66/66 (بلا تغيير)
tools/check_db_banned_columns.py (عبر alembic upgrade head من الصفر على PostgreSQL حقيقي جديد) → OK: no score|rating|grade|risk column
```

**30 اختباراً جديداً حقيقياً هذه الجلسة:**
- `apps/api/tests/test_domain_gates_ex1.py` — 1 (لكنه يفحص 622,080 تركيبة داخلياً).
- `apps/api/tests/test_domain_retention.py` — 14 (دالة نقية، جدولي + حدّي).
- `apps/api/tests/db/test_retention_purge_db.py` — 6 (PostgreSQL حقيقية).
- `apps/api/tests/db/test_ops_audit_log.py` — 6 (HTTP+PostgreSQL حقيقيان).
- `apps/api/tests/db/test_roles_grants.py` — +3 (صلاحيات `0011` الجديدة).

## 6. عطل بيئة حقيقي اكتُشف وأُصلح أثناء هذه الجلسة — حدّ المعدّل المشترك بين كامل جلسة الاختبار

**الاكتشاف:** إضافة اختبارات HTTP حقيقية جديدة (OPS-04) دفعت عدّاد `check_rate_limit`'s المشترك (`anon:127.0.0.1`، كل طلبات المجهول عبر كامل جلسة `pytest` الواحدة تتشارك نفس المفتاح، `RATE_LIMIT_MAX_REQUESTS=10` لكل 60 ثانية) فوق الحد، فأخفقت اختبارات أخرى غير متعلقة إطلاقاً (`test_public_api_http.py::test_recent_audit_exists_409`, `test_public_api_lens.py::test_create_audit_accepts_source_lens`) بـ`429` بدل نتائجها الحقيقية المتوقَّعة — ليس خطأً في أي منهما، بل تراكم حجم طلبات المجهول عبر كامل التشغيلة.

**التشخيص الفعلي الذي أثبت أنه ليس انحداراً حقيقياً:** تشغيل كامل المجموعة بعد استبعاد ملفات B23 الجديدة فقط أعاد **2455 يمر بلا أي خطأ** (= 2452 + 3 اختبارات `test_roles_grants.py` الإضافية التي لا تلمس HTTP إطلاقاً) — يثبت أن الفشل بسببي الملفين الجديدين حصراً، لا بيئة فاسدة مسبقاً.

**الإصلاح الفعلي:** تقليل عدد طلبات الإنشاء المجهولة في `test_ops_audit_log.py` من 3 إلى 1 (اختبارا الإلغاء يُدرِجان المراجعة مباشرة بـ`insert_audit`، بما أن `cancel_audit` لا يفحص حدّ المعدّل إطلاقاً أصلاً)، + رفع الحدّ لجلسة الاختبار فقط عبر `apps/api/tests/db/conftest.py`'s `os.environ.setdefault("TIBYAN_RATE_LIMIT_MAX_REQUESTS", "500")` (قبل أي استيراد لـ`tibyan.public_api.deps`، الذي يقرأ هذا المتغيّر مرة واحدة عند الاستيراد) — **لا يُغيِّر الإنتاج** (المتغيّر غير مضبوط خارج `pytest` أصلاً، والعتبة الحقيقية 10/60 "عتبة مؤقتة"، `doc/ASSUMPTIONS.md#A17-A18`، تبقى كما هي). لا اختبار حالي يفحص سلوك `429` الفعلي عند بلوغ العتبة (فجوة تغطية منفصلة مُسجَّلة، لم تكن هذه الجلسة), فرفع الحدّ هنا لا يُسقِط أي تأكيد قائم. مُسجَّل `doc/LEARNINGS.md#new` و`doc/DECISIONS.md#D-ENG-B23-5`.

## 7. إعادة تأكيد نقاط التوقف R2 (حرفياً كما طلبت المهمة)

| البند | الحالة المسجَّلة سابقاً | الحالة الفعلية اليوم (2026-11-20، بعد B23) |
|---|---|---|
| B15 (LLM فعّال) | محجوب — لا رصيد | **لا يزال محجوباً، أُعيد الفحص الحي اليوم:** Gemini → HTTP 503 "high demand" (تذبذب شبكي/حمل، لا نفاد رصيد هذه المرة تحديداً، لكن لا يزال غير متاح)؛ DeepSeek → 402 "Insufficient Balance" (مؤكَّد نافد، نفس B12b)؛ Grok/xAI → 403 حدّ الإنفاق الشهري (مؤكَّد نافد، نفس B12b). **لا مزوّد صالح اليوم.** |
| B19/B20 (Chromium حقيقي) | محجوب — "side-by-side configuration is incorrect" (B12b) | **اكتشاف جديد مهم: Chromium حقيقي + جلسة CDP حقيقية نجحتا بالكامل اليوم في بيئة التنفيذ هذه** (§4 أعلاه). هذا **لا يُغلق** B19/B20 بحد ذاته (تبنيان التقاط CDP/تصيير PDF فعليين لم يُبنَيا هنا، خارج نطاق B23)، لكنه يعني أن الحاجز الخارجي المُسجَّل سابقاً (`D-ENG-B7-4`) **قد لا يكون قائماً في كل بيئة تنفيذ بعد الآن** — يحتاج تحققاً من المالك في بيئة الإنتاج/CI الفعلية قبل اعتبار B19/B20 "غير محجوبتين" بثقة كاملة؛ الأرجح أنه جدير بجلسة مخصَّصة لإعادة محاولة B7's الالتقاط الحقيقي أولاً. |
| B21 (ترخيص Disconnect/Tracker Radar) | محجوب — قرار مالك معلَّق | **لا يزال معلَّقاً، بلا تغيير** (`doc/PLAN.md`'s نقطة التوقف #3، لم يرد قرار). |
| B18 (تطبيق الويب R2) | يعتمد على B15 (المطابقة) جزئياً | لا يزال يعتمد على B15 المحجوبة لجزء المطابقة بالنموذج؛ أجزاؤه غير اللي تعتمد على B15 (الرسم البياني، تكامل REG) مبنيّة فعلاً من B14/B16. |
| B22 (حالات الموافقة الكاملة) | يعتمد جزئياً على BEH (B20) | نفس الاعتماد، لم يتغيَّر — لكن انظر صف B19/B20 أعلاه. |

**الخلاصة الصادقة:** لا مرحلة R2 متبقية (B15/B18/B19/B20/B21/B22) أصبحت *مُثبَتة* غير محجوبة اليوم بالمعنى الكامل (لا شيء منها نُفِّذ أو اختُبر فعلياً في هذه الجلسة). **لكن** اكتشاف Chromium الحقيقي يعمل الآن (§4) هو معلومة جديدة حقيقية تستحق قراراً من المالك: إما تخصيص جلسة قادمة لإعادة محاولة B7's التقاط CDP الحقيقي فعلياً بادئ ذي بدء (قبل B19/B20 أنفسهما)، أو تأكيد أن بيئة الإنتاج/CI لا تملك نفس الإتاحة قبل البناء عليها. B15 (LLM) وB21 (ترخيص) يبقيان محجوبين فعلياً بلا تغيير مؤكَّد اليوم.

## 8. فحص أمني (I6/I7/I12) على الفرق الفعلي

- **I6:** `grep` حرفي مباشر على كل ملف جديد/مُعدَّل هذه الجلسة لـ`score|rating|grade|risk` + العبارات العربية الممنوعة: صفر تطابق حقيقي (التطابقات الوحيدة كانت "upgrade"/"downgrade" الحرفية في أسماء دوال Alembic القياسية — احتواء كلمة "grade" كسلسلة فرعية بلا علاقة بالمعنى، نفس فئة `doc/LEARNINGS.md#38` المُسجَّلة سابقاً لـ"fine"/"safe"). `tools/check_db_banned_columns.py` نظيف على قاعدة بيانات حقيقية مُهاجَرة من الصفر حتى `0011`.
- **I7:** لا قيمة كوكيز/توكن خام في أي مسار جديد (SEC-05/OPS-04 لا يلمسان بيانات متصفح مرصودة إطلاقاً — `actor`/`detail` كلها معرّفات تطبيق داخلية، لا قيم مستخدم خام).
- **I9/append-only:** `ops.audit_log`/`evid.artifact_lifecycle` كلاهما يرفضان `UPDATE`/`DELETE` فعلياً (`ops.forbid_mutation`)، مُثبَت باختبار حقيقي مباشر ضد كل جدول.
- **I12:** صفر "مخالفة/باطل/غرامة"/"متوافق نظامياً" في أي نص جديد.
- **لا Mock لقاعدة البيانات في أي اختبار جديد** — PostgreSQL حقيقي (Testcontainers) في كل اختبار `tests/db/`.

## 9. اعتمادية جديدة؟ هجرة جديدة؟

- **لا اعتمادية Python/npm جديدة.**
- **هجرة Alembic جديدة واحدة:** `0011_ops_grants_b23` (GRANT فقط، لا تعديل مخطط جدول) — مُختبَرة بتطبيق حقيقي من الصفر (`alembic upgrade head` على حاوية PostgreSQL 16 جديدة) + `test_migrations_apply.py` محدَّث (`version == '0011_ops_grants_b23'`).

## 10. ملخص الحالة بعد B23

B23 منجزة بالكامل حسب نطاقها الموثَّق في `R2-SCOPE.md`: السيناريو الثامن أُعيد فحصه بصدق (لا يزال محجوباً خارجياً)، EX-1 الكامل (622,080 تركيبة) بُني وفحص فعلياً بصفر خلاف، SEC-05 وOPS-04 بُنيا كآليتين حقيقيتين موصولتين بخط الأنابيب الفعلي (الأولى صفر صفوف اليوم بسبب فجوتين خارجيتين منفصلتين مُفصَح عنهما، الثانية صفوف حقيقية غير صفرية من أول استدعاء). صفر انحدار (2482 يمر + 3 مُتخطّاة). الاكتشاف غير المخطَّط (Chromium حقيقي يعمل الآن) مُسجَّل بالكامل لقرار المالك، دون أن يُبنى عليه شيء خارج توثيقه في هذه الجلسة.
