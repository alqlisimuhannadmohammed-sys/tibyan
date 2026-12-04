"""إعادة تصدير `ref.predicate_specs` الحقيقية المبذورة في B3 (لا نسخ يدوي،
DRY) — `tibyan_lab` يحتاج `required_level`/`states_rule` لكل محمول مبذور
فعلياً ليبني `FwdFacts.required_level` دون اختراع رقم جديد.

المصدر الوحيد: `tibyan.adapters.db.taxonomy_seed.PREDICATE_SPECS`
(أربعة صفوف فعلية اليوم، `doc/OPEN_QUESTIONS.md#14/#20`).
"""

from __future__ import annotations

from typing import Any

from tibyan.adapters.db.taxonomy_seed import PREDICATE_SPECS

PREDICATE_SPECS_BY_ID: dict[str, dict[str, Any]] = {
    row["predicate_id"]: row for row in PREDICATE_SPECS
}


def required_level_for(predicate_id: str) -> int | None:
    """`None` لمحمول بلا صف مواصفة بعد (الستة غير المبذورة) — تماماً كما
    يفشل `tibyan.domain.predicates`/`gates` إغلاقاً آمناً (`insufficient_evidence`)
    حين يُقرأ `required_level=None`، لا تخمين قيمة."""
    row = PREDICATE_SPECS_BY_ID.get(predicate_id)
    if row is None:
        return None
    level = row["required_level"]
    return int(level) if level is not None else None


def states_rule_for(predicate_id: str) -> tuple[str, ...]:
    row = PREDICATE_SPECS_BY_ID.get(predicate_id)
    if row is None:
        return ()
    return tuple(row["states_rule"])


__all__ = ["PREDICATE_SPECS_BY_ID", "required_level_for", "states_rule_for"]
