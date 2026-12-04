"""الأنواع المشتركة لكل سيناريو مختبر: الادعاء (`LabClaim`)، النتيجة
المتوقَّعة (`ExpectedOutcome`)، والسيناريو نفسه (`Scenario`) — البنية التي
يصدِّرها كل ملف `tibyan_lab/scenarios/s*.py`، ويستهلكها `harness.py` ليُشغِّل
كل ادعاء ضد `tibyan.domain.gates` الحقيقية ويقارن الناتج بالحقيقة المرجعية.

شكل المانيفست (`to_manifest_dict`) مبنيّ على بنية §1 من
`doc/spec/lab-and-benchmark.md` (مسودة) مع توسعتين صريحتين غير واردتين في
تلك المسودة (مُسجَّلتين في `doc/DECISIONS.md#D-ENG-B6-2`): `expected_kind`
(لأن بعض الادعاءات لا تُنتج حكماً أصلاً من الستة — الاتجاه العكسي بلا حكم،
أو محمول غير مُخصَّص بعد يرفض التقييم صراحة)، و`taxonomy_version`/
`lab_scenarios_version` (مطلوبان صراحةً في مهمة B6 نفسها، غائبان عن المسودة).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from tibyan_lab.site_config import SiteConfig
from tibyan_lab.taxonomy_version import LAB_SCENARIOS_VERSION, TAXONOMY_VERSION


@dataclass(frozen=True)
class LabClaim:
    """ادعاء واحد، بمفردات `packages/schemas/src/schema/taxonomy/*` المغلقة
    حصراً (I17) — لا كود مخترَع في أي حقل هنا."""

    claim_id: str
    quote_text_ar: str
    predicate_id: str
    polarity: str  # taxonomy/polarity
    modality: str  # taxonomy/modality
    condition_type: str  # taxonomy/conditions
    actions: tuple[str, ...]  # taxonomy/actions
    data_categories: tuple[str, ...]  # taxonomy/data-categories
    recipient_type: str  # taxonomy/recipient-types
    direction: str = "forward"  # forward | reverse
    purpose_bound: bool = False
    purpose_attr: int | None = None  # PA0-PA2
    notes_ar: str = ""


@dataclass(frozen=True)
class ExpectedOutcome:
    """الحقيقة المرجعية لادعاء واحد.

    `kind`:
      - `"verdict"`: أحد الأحكام الستة فعلاً (`verdict` + `unmet` +
        `ambiguity_basis` يجب أن تطابق ناتج `decide_forward` بالضبط).
      - `"no_reverse_verdict"`: `decide_reverse` يُرجع `None` حرفياً (جدول
        6.8، الصفوف R1-R4) — لا حكم من الستة، وهذا هو المتوقَّع نفسه.
      - `"raises"`: تقييم الادعاء غير قابل للبناء اليوم بالقواعد الحالية
        (مثال وحيد حتى الآن: محمول غير مُخصَّص بعد، `doc/OPEN_QUESTIONS.md#14`)
        — الحقيقة المرجعية هنا هي الرفض الصريح نفسه، لا حكم مُخترَع
        (CLAUDE.md: "لا تخترع حقيقة مرجعية لا تُشتق فعلاً من البناء").
    """

    kind: str
    verdict: str | None = None
    unmet: tuple[str, ...] = ()
    ambiguity_basis: tuple[str, ...] = ()
    exception_type: str | None = None
    reason_ar: str = ""


@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    title_ar: str
    description_ar: str
    site_config: SiteConfig
    claims: tuple[LabClaim, ...]
    build_facts: Callable[[], Mapping[str, Any]]
    expected: Mapping[str, ExpectedOutcome]
    is_canonical_eight: bool = True
    manifest_notes_ar: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        claim_ids = {c.claim_id for c in self.claims}
        missing = claim_ids - set(self.expected)
        if missing:
            raise ValueError(f"{self.scenario_id}: لا حقيقة مرجعية للادعاءات {sorted(missing)}")


def to_manifest_dict(scenario: Scenario) -> dict[str, Any]:
    """تمثيل JSON قابل للكتابة إلى `ground_truth.json` بجانب الموقع المولَّد."""
    return {
        "scenario_id": scenario.scenario_id,
        "taxonomy_version": TAXONOMY_VERSION,
        "lab_scenarios_version": LAB_SCENARIOS_VERSION,
        "title_ar": scenario.title_ar,
        "description_ar": scenario.description_ar,
        "is_canonical_eight": scenario.is_canonical_eight,
        "site_config": dataclasses.asdict(
            scenario.site_config,
            dict_factory=lambda items: {
                k: (v.value if hasattr(v, "value") else v) for k, v in items
            },
        ),
        "claims": [dataclasses.asdict(c) for c in scenario.claims],
        "expected_results": [
            {"claim_id": claim_id, **dataclasses.asdict(scenario.expected[claim_id])}
            for claim_id in sorted(scenario.expected)
        ],
        "notes_ar": list(scenario.manifest_notes_ar),
    }


__all__ = ["ExpectedOutcome", "LabClaim", "Scenario", "to_manifest_dict"]
