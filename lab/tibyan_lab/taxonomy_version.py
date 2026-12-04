"""ربط صريح بإصدار التصنيف المبذور فعلياً في B3 — لا رقماً مكرَّراً يدوياً.

كل `ground_truth.json` يُصدِره `tibyan_lab` يحمل هذا الإصدار نفسه
(`taxonomy_version`)، تماماً كعمود `core.verdicts.taxonomy_version` الحقيقي
(`apps/api/migrations/sql/0002_core.sql`، يُشترط بقيد مرجعي على
`ref.taxonomy_versions`). إن تغيّر `NORMALIZED_VERSION` مستقبلاً (هجرة تصنيف
جديدة)، تنكشف كل مانيفست Ground Truth قديم فوراً كمنتمٍ لإصدار سابق بدل أن
ينجرف بصمت — هذا ما يطلبه `doc/PLAN.md#B6` صراحة (المانيفست يُعلن إصداره).

مصدر الحقيقة الوحيد هو `tibyan.adapters.db.taxonomy_seed.NORMALIZED_VERSION`
(قيمته الفعلية الآن `"1.2"`، `doc/DECISIONS.md#D-ENG-B3-TAXVERSION`) — لا نسخ
هنا (DRY)، فقط إعادة تصدير باسم أوضح لسياق المختبر.
"""

from __future__ import annotations

from tibyan.adapters.db.taxonomy_seed import NORMALIZED_VERSION as TAXONOMY_VERSION

# `ruleset_version`: لا يوجد ثابت مكافئ في `tibyan.domain.gates` نفسه (البوابة
# لا تحمل رقم إصدار لمنطقها — `doc/OPEN_QUESTIONS.md`)؛ هذا رقم مختبر صرف
# يُسجَّل في كل مانيفست توثيقاً لإصدار *سيناريوهات* `tibyan_lab` نفسها (لا
# منطق البوابة)، ويُرفَع يدوياً كلما تغيّرت بنية سيناريو قائم بما يكفي لتغيير
# حقيقته المرجعية.
LAB_SCENARIOS_VERSION = "b6.1"

__all__ = ["LAB_SCENARIOS_VERSION", "TAXONOMY_VERSION"]
