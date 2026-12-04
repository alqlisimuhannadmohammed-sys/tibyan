"""مُختزلات صغيرة، نقية، تُطبِّق جداول Analysis/Detailed Analysis 5.txt §6.5
حرفياً لتحويل قائمة `tibyan.domain.predicates.Phenomenon` (ما يُفترض أن
E2-E5 الحقيقية تنتجه، `doc/ASSUMPTIONS.md#A9`) إلى الحقول الإجمالية التي
تحتاجها `tibyan.domain.gates.FwdFacts` (`condition_satisfied`,
`states_complete`, `min_state_runs`, `entity_conf`, `max_level`).

هذه ليست إعادة تنفيذ لمحرك اختيار الظاهرة الكامل (§6.4's الترتيب الكلّي بين
مرشَّحات متعددة لكل ادعاء) — ذلك عمل E6 الحقيقي (غير مبني بعد). هي فقط
الجداول الحتمية البسيطة (§6.5.1/§6.5.4) التي تتكرر عبر أكثر من سيناريو
مختبر، فاستُخرجت هنا تفادياً لتكرارها نصاً أربع مرات (DRY)، لا اختراعاً
جديداً فوق النص المصدر.

مقيَّدة فعلياً بنوعي الشرط اللذين تُخصِّص لهما `ref.predicate_specs` الأربعة
المبذورة اليوم (`CONSENT_REQUIRED`/`NONE`، `doc/OPEN_QUESTIONS.md#14`) — أي
نوع شرط آخر يرفع `NotImplementedError` صراحة بدل تخمين نتيجة.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence

from tibyan.domain.predicates import Phenomenon, count_runs_reproduced

# ref.entity_conf ordering (Analysis 5 §6.2: "EntityConf: unknown < inferred <
# documented ≤ verified — البوابة تعامل documented = verified").
_ENTITY_CONF_ORDER: dict[str, int] = {"unknown": 0, "inferred": 1, "documented": 2, "verified": 2}

# الحالات التي يتطلب فيها شرط CONSENT_REQUIRED تحقّق قرار فعلي (الأسطر
# المعلَّمة بـ"*" في جدول 6.5.1).
_DECISION_VERIFIED_STATES = frozenset({"after_reject", "reload_after_reject", "after_withdraw"})

_SUPPORTED_CONDITION_TYPES = frozenset({"CONSENT_REQUIRED", "NONE"})


def min_entity_conf(confidences: Iterable[str]) -> str:
    """الأدنى بين ثقات الكيانات (§6.5.3). قائمة فارغة ⇒ `"unknown"` (الأضيق،
    لا تفاؤل بلا بيانات)."""
    values = list(confidences)
    if not values:
        return "unknown"
    return min(values, key=lambda c: _ENTITY_CONF_ORDER[c])


def max_level_of(phenomena: Sequence[Phenomenon]) -> int | None:
    """أعلى `evidence_level` بين ظواهر (عادة `outcome.supporting`). قائمة
    فارغة أو كل المستويات `None` (`client_blocked`) ⇒ `None`."""
    levels = [p.evidence_level for p in phenomena if p.evidence_level is not None]
    return max(levels) if levels else None


def _session_valid(p: Phenomenon) -> bool:
    return not p.from_challenge_page


def condition_satisfied_for_state(
    condition_type: str, state: str, *, decision_verified: bool | None
) -> bool | None:
    """جدول 6.5.1 لنوعي الشرط المبذورين فعلياً في `ref.predicate_specs`.

    `None` يعني "هذه الحالة ليست مرشِّحة لهذا الشرط إطلاقاً" (مثل
    `after_accept` مع `CONSENT_REQUIRED`) — تمييزاً عن `False` ("مرشِّحة لكنها
    لم تتحقق بعد")، تماماً كما يفرّق G1 بين غياب الحقيقة وفشل الشرط.
    """
    if condition_type == "CONSENT_REQUIRED":
        if state == "before":
            return True
        if state in _DECISION_VERIFIED_STATES:
            return decision_verified is True
        return None
    if condition_type == "NONE":
        return True
    raise NotImplementedError(
        f"condition_type={condition_type!r} خارج ما تُخصِّصه ref.predicate_specs "
        "اليوم (doc/OPEN_QUESTIONS.md#14) — لا تخمين."
    )


def states_complete_and_min_runs(
    *,
    condition_type: str,
    required_states: Iterable[str],
    sessions_by_state: Mapping[str, Sequence[Phenomenon]],
) -> tuple[bool, int]:
    """§6.5.4's "اتفاق بالغياب" (negative-claim agreement) case: كل حالة من
    `required_states` تحتاج ≥1 جلسة صالحة متحقَّق قرارها (حين ينطبق)، و
    `min_state_runs` هو أقل عدد جلسات صالحة عبر هذه الحالات.
    """
    counts: list[int] = []
    for state in required_states:
        phenomena = [p for p in sessions_by_state.get(state, ()) if _session_valid(p)]
        verified = [
            p
            for p in phenomena
            if condition_satisfied_for_state(
                condition_type, state, decision_verified=p.decision_verified
            )
            is True
        ]
        run_count = count_runs_reproduced(verified, consent_state=state) if verified else 0
        counts.append(run_count)
    if not counts or any(c < 1 for c in counts):
        return False, min(counts) if counts else 0
    return True, min(counts)


__all__ = [
    "condition_satisfied_for_state",
    "max_level_of",
    "min_entity_conf",
    "states_complete_and_min_runs",
]
