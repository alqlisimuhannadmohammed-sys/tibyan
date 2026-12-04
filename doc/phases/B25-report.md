# B25-report.md — R3 kickoff: POL-11 (مواءمة النسختين العربية والإنجليزية)

**2026-11-22/23.** `doc/phases/R3-SCOPE.md` كُتب فعلياً (مسح كتالوج Analysis 1 §2.3 لكل بند موسوم `R3`، 20 معرِّفاً عبر 10 فئات؛ تفصيل كامل + تقسيم مقترح B25-B31 في الملف نفسه).

**POL-11 (Analysis 2 §3.10.5):** `tibyan.domain.lang_alignment` (جديد، نقي) — مواءمة على مستوى الادعاء (`core.claims` مُفلترة بـ`language`)، مراسٍ = `claim_type` + تقاطع (`actions`/`data_categories`/`recipient_types`/`purposes`)، تصنيف خمسة أنواع حرفية (`OMISSION`/`POLARITY_FLIP`/`SCOPE_DIFF`/`QUALIFIER_DIFF`/`STYLE_ONLY`، الأخير يُتجاهل فعلاً). `tibyan.worker.stages._compute_and_insert_lang_diffs` (يُستدعى من `run_build_graph`): أول كاتب حقيقي لـ`core.observations` في تاريخ المستودع (نوع `LANG_DIFF`، بالقاموس المغلق منذ B2/B3 بصفر كاتب). `GET /audits/{id}/observations` (Stage 1) وعرض الويب (`ZeroActionEgressSection.tsx`) يخدمان النوع الجديد **بلا أي تعديل** — كانا عامّين بالفعل، فسطح "W" من POL-11 (B/W) محقَّق مجاناً.

**غير مبنيّ (مُفصَح عنه، لا يحجب):** ربط الفرق بـ`core.verdicts.limitations` (جملة Analysis الثانية) — يحتاج كود `limitation` جديد غير موجود بالقاموس المغلق (I17، قرار مالك مطلوب، `doc/OPEN_QUESTIONS.md#96`). خط الأنابيب الحقيقي اليوم لا يستخرج أي ادعاء `language='en'` (B8 الشريحة الرفيعة) فالكاتب الجديد يُنتج صفر صفوف على بيانات حية اليوم، حقيقي ومُختبَر بقاعدة بيانات حقيقية ببيانات مُدرَجة يدوياً (`doc/OPEN_QUESTIONS.md#97`، نفس شكل B16/B17/B22).

**اختبارات:** 5 دوال نقية (`test_domain_lang_alignment.py`، يغطي الأنواع الخمسة في اختبار واحد + حالات حدّية) + 2 PostgreSQL حقيقية (`test_lang_alignment_wiring_db.py`: مطابقة ثنائية اللغة حقيقية + idempotency، ومراجعة أحادية اللغة تنتج صفر صفوف صادقة).

**صفر انحدار:** `uv run pytest -q -m "not live_llm"` **3950 يمر + 4 مُستبعدة + 13 عطل بيئي سابق الوجود غير مرتبط** (`doc/LEARNINGS.md#74`، نفس 13 ملفاً بالضبط من B21/B22 — `PermissionError` حقيقي على مجلد pytest المؤقت، غير مرتبط بهذا التغيير، مُعاد رصده لا مُصلَح). `ruff`/`mypy` (138 ملفاً)/`lint-imports` (7/7) كلها نظيفة. لا تعديل TypeScript/ويب فعلي (الويب يخدم النوع الجديد عاماً بلا كود جديد)، فلم تُشغَّل `npm` هذه الجلسة.

**Stage 3 (قرار مُصيِّر PDF، `doc/OPEN_QUESTIONS.md#5`):** لم يُلمَس — خارج نطاق هذه الجلسة، تبقى مفتوحة كما تركتها الجلسة السابقة (التي لم تُنفِّذ أي عمل فعلي فيها رغم تقرير مغاير).
