"""مثال توضيحي لطبقة `domain` النقية — سقالة B1 فقط.

لا I/O، لا استيراد من أي طبقة أخرى، لا مكتبة إطار عمل. مُفحوصة بـ
mypy --strict (per pyproject.toml [[tool.mypy.overrides]] module =
"tibyan.domain.*"). المنطق الحقيقي لبوابات القرار (decide_forward/
decide_reverse, V0, i1_direct, ...) يُبنى في B4 من doc/spec/gates.md.
"""

from __future__ import annotations

_CLOSED_VERDICTS: frozenset[str] = frozenset(
    {
        "direct_contradiction",
        "potential_inconsistency",
        "missing_disclosure",
        "ambiguous_disclosure",
        "consistent",
        "insufficient_evidence",
    }
)


def is_closed_verdict(value: str) -> bool:
    """Return True iff *value* is one of the six closed verdicts (I6).

    Pure function: no I/O, no side effects, no imports outside stdlib.
    """
    return value in _CLOSED_VERDICTS
