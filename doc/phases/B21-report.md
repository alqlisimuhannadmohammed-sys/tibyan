# B21 — تقرير (ذكاء الجهات العميق، ENT-02/05/06)

**ما بُني:** `tibyan.domain.entity_resolution` (دمج/تقاطع المصادر ENT-05 + حل كيان للتدقيق ENT-06، نقي 100%) + `tibyan.adapters.db.entity_seed` (يفسِّر الأرشيفين الحقيقيين المخبَّأين من B0 — `references/repos/disconnect-tracking-protection-master.zip`/`tracker-radar-main.zip`، CC BY-NC-SA 4.0، `doc/licenses.md#B21`) + هجرة `0013_seed_entities` تبذر **20,190 جهة حقيقية** (809 منها `verified` بتقاطع مصدرين فعلي). `run_enrich_entities` (كانت B8 ثابتة دائماً) تستعلم السجل حقيقياً الآن وتكتب `core.audit_entities.registry_entity_id` فعلياً عند تطابق — يغلق جزءاً من فجوة B14 الموثَّقة. استُعمل البيانات المخبَّأة من B0 (لا جلب شبكي جديد)، بموافقة مالك صريحة على الترخيص غير التجاري (`doc/DECISIONS.md#D-OWNER-8`).

**عمداً غير مُبنيّ:** نداء LLM حي لـENT-06 (توجيه الجلسة: بيانات لا نداءً حياً)؛ قراءة `domains/<country>/*.json` الأضخم من Tracker Radar (فئة/انتشار أدق، 46,876 ملفاً) — جهات Tracker Radar المنفردة تبقى `other_documented`. لمنع كسر عشرات الاختبارات/سيناريوهات القائمة على القيمة الاحتياطية القديمة، نطاق بلا تطابق سجل يبقى `confidence='documented'` (كما كان)، لا `'unknown'` — تحسين إضافي، لا استبدال.

**الاختبارات:** 16 جديدة حقيقية (10 نقية + 4 تفسِّر الأرشيفين الحقيقيين مباشرة + 2 PostgreSQL). `apps/api/tests/db/` بالكامل (167) على Testcontainers نظيف صفر انحدار؛ `ruff`/`mypy`/`lint-imports` (7/7) نظيفة.

**بلا عائق حقيقي.**

**التالي:** B15 (البوابات الكاملة، تحتاج مزوّد LLM فعّال) أو B18 (الويب R2) — كلاهما لا يزال محجوباً بقرارات سابقة منفصلة.
