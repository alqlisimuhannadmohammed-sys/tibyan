# stage1-quickfixes-report.md — إصلاحات سريعة (خارج تسلسل B-series)

**2026-11-22.** تنفيذ أربعة قرارات مالك صريحة من `doc/OPEN_QUESTIONS.md`. `doc/phases/R2-SCOPE.md` يبقى ملف النطاق الحاكم (لا `R3-SCOPE.md` بعد) — هذه الجلسة خارج تسلسله عمداً (إصلاحات سريعة لا بند كتالوج جديد)، فلم تُعدَّل.

## #1/#3 — توثيق فقط
الترخيص (`D-OWNER-1`/`D-OWNER-8`) والتسمية "قرينة" (`D-OWNER-3`) كانا محسومين فعلاً؛ أُضيف `D-OWNER-9` (تأكيد متقاطع، لا تكرار). تحقَّق مباشرة (`grep`): "قرينة"/Qarina غائبة كلياً عن `apps/web/src`، وفي `apps/extension` تظهر فقط داخل تعليقات/اختبارات تمنعها من أي DOM — لا تعديل واجهة لازم.

## #6 — MAT-03 حي
`TIBYAN_LLM_GATE_ENABLED=1` في `.env` المحلي. **ثلاث محاولات حية حقيقية لـGemini اليوم فشلت جميعاً** (503 → ReadTimeout → 503، نفس تصنيف B15b "مُحمَّل فوق طاقته"). `doc/OPEN_QUESTIONS.md#37` مُحدَّث. لا تشغيل MAT-03 حي اكتمل اليوم؛ المسار الحتمي يبقى صاحب الحكم الوحيد (مُعاد تأكيده باختبارات `FakeLLMProvider` القائمة بلا تعديل).

## #7 — نقطة `observations`
`GET /audits/{id}/observations` جديدة (`routes_audits.py`) تقرأ `core.observations` الحقيقي (B2/B3، صفر كاتب حتى الآن) — 200 بـ`rows: []` صادقة، لا 404 (لا مرحلة تحسبها، خلافاً لـ`/coverage`). `ZeroActionEgressSection.tsx` **امتداد حقيقي لمكوّن موجود** (لم يكن فارغاً: كان يعرض نص "غير متاح بعد" صراحة فقط) — الآن يعرض الصفوف الحقيقية عبر خاصية `observations` اختيارية، مع تسميات من القاموس المغلق `observation-types.schema.json`. موصول في `ResultPage.tsx`. اختباران جديدان (`test_observations_endpoint.py` ×3، `ZeroActionEgressSection.test.tsx` ×4).

## #8 — `fp_key` حقيقي
`tibyan.adapters.db.audit_secrets` (جديد): `ensure_fp_key`/`get_fp_key_hex` ضد `ops.audit_secrets` (موجود منذ B3، صفر كاتب). `run_validate_target` يولِّده مرة لكل مراجعة؛ `/agent/v1/jobs/claim` يستعلمه حيّاً بدل `"00"*32`. **`evid.seal_evidence()` كانت بالفعل** تحذفه عند الختم (تحقَّق مباشرة من `0004_functions_triggers.sql` — افتراض المالك صحيح، لا تعديل لازم). اختبار حقيقي (`test_audit_secrets_fp_key.py` ×4): توليد حقيقي ≠ الثابت القديم، idempotent، استرجاع عبر شكل claim الحقيقي، اختفاء بعد seal (I7: لا طباعة للقيمة الخام).

## الفحوصات
`ruff`/`mypy`/`lint-imports` (7/7)/schemas codegen نظيفة. `uv run pytest -q -m "not live_llm"`: **3956 يمر + 4 مُستبعدة، صفر فشل**. `npm typecheck/lint/format:check` نظيفة؛ web **55/55** (51+4)، extension **66/66** (بلا تغيير). لا هجرة جديدة (كل الجداول موجودة مسبقاً).
