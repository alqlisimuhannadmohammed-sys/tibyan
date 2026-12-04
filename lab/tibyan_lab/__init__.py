"""تبيان — المختبر (`lab/`, B6).

مولّد مواقع اختبار معلَّمة (Ground Truth بالبناء لا بالاستنتاج)، يُشغَّل ضد
دوال `tibyan.domain` الحقيقية (`gates.decide_forward`/`decide_reverse`,
`predicates.evaluate_predicate`, `verifiability.classify_verifiability`,
`limitations.derive_limitations`) بلا أي محاكاة لمنطق القرار نفسه — فقط
الحقائق السلوكية (ما كان سيُرصد من متصفح حقيقي) هي ما يُبنى هنا اصطناعياً،
ويُفصَح عن ذلك صراحة في كل سيناريو (`doc/phases/B6-report.md`).

**Lab Mode معزول بنيوياً عن الإنتاج**: لا حزمة إنتاجية (`tibyan`,
`tibyan_scanner`, `tibyan_renderer`) يجوز أن تستورد `tibyan_lab` إطلاقاً —
عقد `production-never-imports-lab` في `.importlinter` يفرض هذا، لا مجرد
توثيق. علم البيئة `TIBYAN_LAB_MODE_ENABLED` (`tibyan_lab.capability`)
معطَّل افتراضياً، ويُفحَص بوضوح لأي نقطة دخول مستقبلية (B7+) تنفّذ فحصاً
فعلياً على مضيف `*.lab`.
"""

from __future__ import annotations

__all__: list[str] = []
