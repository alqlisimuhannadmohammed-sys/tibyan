# B22-report.md — مصفوفة حالات الموافقة (CON-04/CON-06)

**تاريخ:** 2026-11-21. **الحالة: ◐ جزئية بصدق، ليست ☑.** منطق المصفوفة/ثبات الرفض حقيقي بالكامل، مختبَر، وموصول بخط الأنابيب الحقيقي وبواجهتي API/الويب — لكن عمودا `reload_after_reject`/`after_accept` لا يحملان بيانات حقيقية على خط الأنابيب الفعلي اليوم (لا جلسات لهما بعد)، فيعرضان `not_tested` الحقيقي (حالة مغلقة صحيحة، لا نقصاً مُخفى).

## 0. قرار النطاق الحاسم (يُقرأ أولاً)

`doc/phases/R2-SCOPE.md`'s صف B22 (قبل هذه الجلسة) كان ينص حرفياً: *"يحتاج BEH جزئياً لمصفوفة حدث×حالة الكاملة (قد يتداخل مع B20)"* — لا ذكر لـE3 (مؤتمِت الموافقة) في هذا الصف تحديداً. تقرير B20 نفسه (`doc/DECISIONS.md#D-ENG-B20-1`) كان قد كتب أن "محرك E3 يُنفِّذ CON-04/CON-06... المسندتين صراحة لـB22" — لكن عند قراءة Analysis مباشرة (الكتالوج §2.3، Analysis 6 §7.7.7's جدول المصفوفة الحرفي الكامل، Analysis 4 §5.5's وصف E3) **لا يوجد نص واحد يربط الاثنين صراحة**؛ تلك كانت صياغة اجتهادية من B20، لا نص Analysis. منطق الخلايا الخمس (`observed`/`not_observed`/`not_tested`/`invalid_session`/`out_of_claim_scope`) ومقارنة ثبات الرفض (CON-04) كلاهما **اشتقاق نقي حتمي فوق أدلة حالة موافقة مُسجَّلة أصلاً** — لا يحتاجان نقراً حياً حقيقياً على لافتة ليكونا حقيقيين ومفيدين، فقط بيانات أغنى (أعمدة أكثر) حين تتوفر جلسات `reload_after_reject`/`after_accept` حقيقية مستقبلاً.

**القرار: بناء منطق المصفوفة/CON-04 بالكامل هذه الجلسة، عدم بناء E3.** مُسجَّل `doc/DECISIONS.md#D-ENG-B22-1`.

## 1. ما كان موجوداً فعلياً قبل هذه الجلسة (تحقَّق منه بالقراءة المباشرة)

- `ref.consent_state` (enum، 5 قيم: `before`/`after_reject`/`reload_after_reject`/`after_accept`/`after_withdraw`) موجود منذ `0001_ref.sql` (B3).
- `core.event_analysis.phenomenon_key` (B24) يكتب فعلياً `f"{consent_state}:{target_etld1}:{event_type}:{sorted(identifier_classes)}"` لكل حدث حقيقي — أي أن بيانات العمود الذي تحتاجه CON-06's مصفوفة (حالة الموافقة لكل حدث) **كانت جاهزة بالفعل** من B24، بلا مستهلك لها.
- `tibyan.domain.predicates._CONDITION_CANDIDATE_STATES` (B4) يحوي فعلاً خريطة "أي حالات موافقة مرشَّحة لأي `condition_type`" — نفس ما تحتاجه CON-06 لتحديد `out_of_claim_scope`، خاص (`_` prefix) لا يُصدَّر.
- `run_validate_target` (`tibyan.worker.stages`) يُدخل فعلياً أربع جلسات فقط: `before#1/2`, `after_reject#1/2` — لا `reload_after_reject`/`after_accept` على الإطلاق.
- لا جدول `core.consent_matrix_cells`/`core.consent_persistence_checks` موجود؛ لا منطق مصفوفة مبنيّ في أي مكان.

## 2. ما بُني فعلياً

### 2.1 `tibyan.domain.consent_matrix` (جديد، نقي بالكامل)
- `build_consent_matrix(*, condition_type, sessions, observations, states=MATRIX_STATES) -> Matrix` — لكل (ظاهرة، حالة)، يحسم واحداً من خمس حالات خلية حصراً، بالترتيب: `out_of_claim_scope` (الحالة خارج `CONDITION_CANDIDATE_STATES` لنوع الشرط) → `not_tested` (صفر جلسات لهذه الحالة إطلاقاً) → `invalid_session` (جلسات موجودة لكن كلها غير صالحة: جدار بوت أو قرار غير مؤكَّد) → `observed`/`not_observed` (حسب ظهور الظاهرة في الجلسات الصالحة).
- `check_reject_persistence(matrix) -> list[PersistenceCheckResult]` (CON-04) — يقارن خلية `after_reject` بخلية `reload_after_reject` لكل صف؛ النتيجة الوحيدة التي تُعَدّ "تكراراً" حقيقياً هي انتقال `not_observed`→`observed`؛ أي تركيبة أخرى `honored`، وأي عمود غير متاح (`not_tested`/`invalid_session`/`out_of_claim_scope`) ينتج `cannot_determine` (لا تخمين).
- إعادة استعمال DRY: `tibyan.domain.predicates.CONDITION_CANDIDATE_STATES` (اسم عام جديد لنفس القاموس الخاص الذي تستعمله `evaluate_predicate` فعلاً) — لا تعريف ثانٍ لنفس القاعدة.

### 2.2 هجرة `0012_consent_matrix.sql` (جديدة)
- `core.consent_matrix_cells` (CON-06) و`core.consent_persistence_checks` (CON-04) — جدولان مشتقّان عاديان (بلا `row_hash`، ليسا append-only، نفس نمط `core.coverage`/`core.event_analysis`؛ `doc/DECISIONS.md#D-ENG-B22-3`)، بمفاتيح فريدة تسمح بـ`ON CONFLICT ... DO NOTHING` idempotent.
- GRANT صريح لـ`tibyan_api`/`tibyan_worker` ضمن نفس الهجرة (الجدولان جديدان، لم يشملهما GRANT 0006 الأصلي — نفس نمط `0011_ops_grants_b23.sql`).

### 2.3 `tibyan.worker.stages._compute_and_insert_consent_matrix` (جديدة)
تُستدعى من `run_build_graph`'s `apply()` مباشرة بعد `_compute_and_insert_coverage` (نفس موضع B13/B16's الحقائق المشتقة). تقرأ:
- `core.claims` (`claim_id`, `condition_type`) لكل مطالبة في المراجعة.
- `evid.sessions` (`session_id`, `flow`, `banner_outcome`) لتحديد صلاحية كل جلسة (`bot_wall` من `banner_outcome='BANNER_BLOCKED_BY_BOT_WALL'`).
- `core.event_analysis.phenomenon_key` مربوطاً بـ`evid.events.session_id` — يُقسَّم على أول `:` لاستخراج (consent_state، row_key) معاً، بلا إعادة حساب فئات المعرّفات (DRY مع B24).

**قراءات هندسية مُعلَنة** (نفس انضباط `run_analyze_behavior` في B24): consent_state لجلسة بلا أحداث يُستنتَج من `flow` (نفس تبسيط `_phenomena_for_audit`)؛ `decision_verified` يُقرأ `True` لأي حالة غير `before` (لا إشارة E3 حقيقية بعد) — مُسجَّلتان `doc/ASSUMPTIONS.md#A45/A46`.

### 2.4 `GET /audits/{id}/consent-matrix` + `AuditLinks.consent_matrix`
`ConsentMatrixOut`/`ConsentMatrixRowOut`/`ConsentMatrixCellOut`/`ConsentPersistenceOut` (Pydantic، `tibyan.public_api.schemas`) — 404 حقيقي (`NotFoundError`) قبل `build_graph`، نفس انضباط `/coverage`.

### 2.5 واجهة الويب: `ConsentMatrixTable.tsx`
مُركَّبة داخل `ResultPage` بعد `EvidenceGraph`. جدول HTML حقيقي بعبارات Analysis 6 §7.7.7 الحرفية (رُصد (k/n)، لم يُرصد (k جلسات)، لم تُختبر هذه الحالة، جلسة غير صالحة: [السبب]، لا يدحض ولا يثبت) + قائمة ثبات الرفض (CON-04). يلبي صراحة سطح `B/W` الذي يطلبه كتالوج CON-06 تحديداً (خلافاً لـEVD-07's `B` وحدها في B13 — لم تُبنَ واجهة وقتها عمداً، أما CON-06 فيطلبها الكتالوج صراحة).

## 3. الاختبارات الحقيقية الجديدة

- `apps/api/tests/test_domain_consent_matrix.py` (25 اختباراً، دوال نقية): كل حالة خلية منفردة + شبكة `itertools.product` شاملة (16 تركيبة: جلسة موجودة؟×صالحة؟×مرصودة؟×مرشَّحة؟) تتحقق أن كل تركيبة تحسم خلية واحدة فقط من الخمس، بلا تركيبة غير مُعرَّفة؛ اختبارات CON-04 الأربعة (تكرار، ثلاث تركيبات "ثابت"، وأربع حالات "تعذّر التحديد").
- `apps/api/tests/db/test_consent_matrix_db.py` (4 اختبارات، PostgreSQL حقيقي): مُشغَّلة فعلياً هذه الجلسة (انظر §5) — خلية `observed` حقيقية، تمييز `not_observed`/`not_tested` حقيقي، تكرار CON-04 حقيقي عبر جلستين فعليتين، وiidempotency حقيقي (إعادة تشغيل المرحلة لا تُضاعف الصفوف).
- `apps/web/src/components/ConsentMatrixTable.test.tsx` (5 اختبارات): العبارات الحرفية الخمس تُعرَض، التمييز `not_observed`/`not_tested` لا يتطابقان نصياً، نتيجة CON-04 تُعرَض، حالة فارغة حقيقية، وفحص I6/I12 الشامل (لا score/grade/rating/risk/مخالفة/باطل/غرامة/متوافق نظامياً).

## 4. اكتشاف بيئي مهم هذه الجلسة — PostgreSQL حقيقي متاح فعلياً (خلافاً لافتراض B24)

B24 خلصت إلى "لا Docker/Postgres إطلاقاً" بناءً على فشل `docker info` عبر أداة Bash وحدها. هذه الجلسة أعادت نفس الفحص عبر PowerShell (الصدفة الأساسية المتاحة لهذه الجلسة) فوجدت Docker Desktop يعمل فعلياً، وحاوية `project-postgres-1` (PostgreSQL 16، منفذ 5433) قائمة منذ 44 ساعة. **كل اختبارات `apps/api/tests/db/` الجديدة والقديمة عملت ضد PostgreSQL 16 حقيقي فعلياً هذه الجلسة عبر Testcontainers — صفر تخطٍّ.** مُسجَّل `doc/DECISIONS.md#D-ENG-B22-4`، `doc/LEARNINGS.md#72`.

إضافة إلى ذلك: حاوية التطوير الدائمة (`project-postgres-1`) كانت عالقة فعلياً عند `0010_seed_regulatory` (لم تُحدَّث منذ ما قبل B23/B24). محاولة تطبيق الهجرات عليها عبر `alembic upgrade head` (CLI ثم عبر Python API مباشرة) علّقت بلا نهاية مرتين — تبيَّن أن السبب هو **نفس عطل `localhost`→DNS الموثَّق مسبقاً** (`doc/DECISIONS.md#D-ENG-B4-8`، `doc/LEARNINGS.md#55/#61`)، الذي وُثِّق سابقاً فقط لاتصال `psycopg`/`PostgresContainer` المباشر — تبيَّن أنه ينطبق أيضاً على استدعاء `alembic` نفسه. استبدال `localhost` بـ`127.0.0.1` حرفياً في `TIBYAN_MIGRATE_DATABASE_URL` حلّ المشكلة فوراً؛ طُبِّقت الهجرات حتى `0012_consent_matrix` فعلياً، و`tools/check_db_banned_columns.py` شُغِّل ضدها (نظيف). مُسجَّل `doc/LEARNINGS.md#73`.

كما تبيَّن أن `uv` نفسه غير متاح على `PATH` في هذه الجلسة (كلا الصدفتين) — استُعملت أدوات `.venv/Scripts/*` المثبَّتة فعلياً في المستودع مباشرة (سلوكياً مطابقة لـ`uv run`)، مُسجَّل `doc/DECISIONS.md#D-ENG-B22-5`.

## 5. الانحدار الكامل (كل رقم أُعيد تشغيله فعلياً اليوم)

- `pytest -q -m "not live_llm"`: **3896 يمر + 3 مُستبعدة** (أول تشغيل كان فيه عطل واحد حقيقي — `test_alembic_version_is_head` تتحقق من سلسلة رأس ثابتة قديمة، أُصلح بتحديثها إلى `"0012_consent_matrix"` — لا انحدار منطقي، تحديث اختبار متوقَّع عند إضافة هجرة).
- **13 عطل بيئي سابق الوجود، غير مرتبط بـB22، مُعاد إنتاجه بمعزل عن أي تعديل من هذه الجلسة:** `apps/api/tests/test_adapters_llm_doubles.py` (4 اختبارات) و`lab/tests/test_generator.py` (9 اختبارات) تفشل بـ`PermissionError`/`FileExistsError` حقيقي على مجلد `pytest-of-<user>` المؤقت (أو مكافئه تحت `--basetemp` مخصَّص) — عطل نظام ملفات Windows حقيقي، لا علاقة له بـconsent_matrix، لا بملف لمسته هذه الجلسة. مُفصَح عنه لا مُخفى، `doc/LEARNINGS.md#74`.
- `ruff check .`: نظيف (بعد إصلاح ترتيب استيراد + أسطر طويلة اكتشفها ruff نفسه).
- `mypy` (بلا وسيطة مسار، كامل المشروع): **نظيف، 128 ملفاً**.
- `PYTHONUTF8=1 lint-imports`: **7/7 عقود محفوظة** (`domain-is-pure` ضمنها — `tibyan.domain.consent_matrix` نقي بالكامل، يستورد فقط `tibyan.domain.predicates`).
- `python packages/schemas/codegen/generate.py --check`: نظيف (لا تغيير على أي مخطط JSON هذه الجلسة).
- `npm run typecheck`/`lint`/`format:check`: نظيفة على web/extension/schemas.
- `npx jscpd --config .jscpd.json`: نظيف (exit 0).
- `npm test` (web): **46/46** (كانت 41/41 — +5 من `ConsentMatrixTable.test.tsx`).
- `npm test` (extension): **66/66** (بلا تغيير، لم تُلمَس الإضافة).
- `tools/check_db_banned_columns.py` (ضد PostgreSQL حقيقي مُهاجَر حتى `0012_consent_matrix`، منفذ 5433 محلي): **نظيف** — لا عمود score/rating/grade/risk في ref/core/evid/ops.

## 6. فحص أمني (I6/I9/I12/I18) على الفرق الفعلي

- **I6:** لا حقل رقمي/نسبة مئوية في `ConsentMatrixCellOut`/`MatrixCell` — فقط أكواد مغلقة (`cell_state`) + عدّادات صحيحة صريحة (`observed_sessions`/`valid_sessions`، زوج دائماً، لا رقم منفرد يوحي بدرجة). فحص نصي مباشر (`grep -i "score\|grade\|rating\|risk"`) على كل ملف جديد: صفر تطابق.
- **I9:** `core.consent_matrix_cells`/`core.consent_persistence_checks` **ليستا** append-only عمداً (قرار مُعلَن، `D-ENG-B22-3`) — حقائق مشتقة قابلة لإعادة الحساب، لا دليلاً أولياً؛ لا تُكسَر أي ضمانة I9 لأنها لا تلمس `evid.*`/`evid.ledger` إطلاقاً.
- **I12:** فحص نصي مباشر على `consent_matrix.py`/`ConsentMatrixTable.tsx`/`strings.ts`: صفر تطابق لـ"مخالفة"/"باطل"/"غرامة"/"متوافق نظامياً".
- **I18:** هذه المصفوفة **ليست** حكماً ولا تدخل تغطية الأدلة أو `core.verdicts` — عرض معلوماتي مواز فقط (نفس تموضع REG في B16)، لا تعديل على `run_gate`/`run_match`/`core.coverage`.

## 7. اعتمادية جديدة؟ هجرة جديدة؟

لا اعتمادية Python/TS جديدة. هجرة واحدة جديدة: `0012_consent_matrix.sql` (جدولان مشتقّان + GRANT)، طُبِّقت فعلياً على Testcontainers (كل تشغيلة اختبار) وعلى حاوية التطوير الدائمة (يدوياً، هذه الجلسة).

## 8. غير مكتمل (مُفصَح عنه، لا مُخفى)

- `reload_after_reject`/`after_accept` لا جلسات حقيقية لهما على خط الأنابيب الفعلي اليوم — المصفوفة تعرض `not_tested` الحقيقي لهما (بيانات حقيقية، صحيحة، لكن ناقصة الثراء). `doc/OPEN_QUESTIONS.md#83`.
- خيار عرض "حسب الادعاء" (toggle ثانٍ يذكره Analysis 6 §7.7.7) لم يُبنَ — فقط "حسب الظاهرة". `doc/OPEN_QUESTIONS.md#84`، `doc/DECISIONS.md#D-ENG-B22-2`.
- E3 (أتمتة الموافقة الحقيقية) لم تُبنَ — قرار نطاق مُعلَن (§0 أعلاه)، لا فجوة مخفية.

## 9. ملخص الحالة بعد B22

منطق CON-04/CON-06 حقيقي بالكامل، مختبَر (29+5 اختباراً جديداً)، موصول بخط الأنابيب الحقيقي (`run_build_graph`) وبواجهتي API (`GET /consent-matrix`) والويب (`ConsentMatrixTable.tsx`) — يفي بمتطلب `R2-SCOPE.md`'s صف B22 حرفياً ("BEH جزئياً لمصفوفة حدث×حالة الكاملة"، لا بناء E3). الفجوة المتبقية (أعمدة `reload_after_reject`/`after_accept` فارغة من بيانات حقيقية) خارجية بالكامل (تحتاج E3 أو بديلاً تقنياً لإنتاج تلك الجلسات)، لا داخلية في منطق B22 نفسه.

**توصية المرحلة التالية (من `R2-SCOPE.md`):** B15 (بوابات كاملة + مطابقة نموذج، لا يزال محجوباً بنفاد رصيد LLM الثلاثي) أو B18 (تطبيق الويب R2 المتبقي) أو B21 (ذكاء الجهات العميق، لا يزال محجوباً بقرار ترخيص Disconnect/Tracker Radar) — الثلاثة لا تزال تنتظر نفس نقاط التوقف المسجَّلة سابقاً، لم يتغيّر أي منها هذه الجلسة.
