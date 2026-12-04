# B15a-report.md — المطابقة والبوابات الحتمية الجزئية (MAT-04/06/08 + C13-C20)

**2026-11-21، ◐ جزئية بصدق، لا LLM مُستعمَل (كما طُلب صراحة).**

## المُنجَز
- **MAT-04 (إصلاح حقيقي، لا تحسين):** `run_gate`/`run_match` كانا يمرران `max_level=None`/`entity_conf="documented"` ثابتين دائماً — فكانت بوابة P تفشل حتماً لأي تناقض حقيقي. أصبحا يُشتقان من `core.event_analysis`/`core.audit_entities` (B24/B21) مع احتياطي آمن للسيناريوهات القديمة.
- **MAT-06:** `runs_reproduced` أصبح يعدّ الجلسات التي طابقت المحمول فعلياً (`outcome.supporting`) لا أي جلسة موجودة في نفس الحالة.
- **MAT-08:** `tibyan.domain.disclosure_cover.compute_cover` (جديد) + `tibyan.worker.stages._compute_and_insert_reverse_gate` (جديد) — أول استدعاء حقيقي لـ`decide_reverse` (موجودة منذ B4 بلا مستدعٍ). ينتج `missing_disclosure`/`ambiguous_disclosure` حقيقيين.
- **C13-C20:** تصحيح افتراض جوهري — هذه تعديلات REST/تصنيف (Analysis 6 §9.1)، لا امتداد لـC1-C12. خمسة مبنية فعلاً منذ B9-B11 (C13/C14/C16/C18/C19، اكتُشفت بالقراءة لا بالبناء). C17 (`gate_checklist[]`/`caveats[]`) بُنيت هذه الجلسة في `tibyan.domain.gate_checklist` ووُصلت بـ`GET /audits/{id}/report`؛ `sentence_ar` مؤجَّل.

## غير مُنجَز (مُفصَح)
C15 (نقطتا مستند/أثر)، بقية C20 (أربع قيم تصنيف)، `sentence_ar`، تقاطع فئة البيانات في `compute_cover`، و`matches_recipient` الأمامي (لا يزال تبسيط B8).

## الاختبارات
8 نقية جديدة (`test_domain_disclosure_cover.py`/`test_domain_gate_checklist.py`) + 2 PostgreSQL حقيقية (`test_mat_wiring_db.py`: تثبت `potential_inconsistency`/ceiling=`direct` من جلستين حقيقيتين، وتثبت `missing_disclosure` حقيقياً). **صفر انحدار:** `apps/api/tests/db/` بالكامل 169/169 يمر (Testcontainers)؛ `ruff`/`mypy`/`lint-imports` (7/7) نظيفة.

## القرارات
تفصيل كامل في `doc/DECISIONS.md#قرارات-هندسية—B15a`.

## التالي
B15b (MAT-03، مطابقة بمخرجات نموذج منظَّمة) — يحتاج مزوّد LLM فعّال الرصيد (`doc/OPEN_QUESTIONS.md#37`).
