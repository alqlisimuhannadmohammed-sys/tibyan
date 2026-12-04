"""سجلّ كل سيناريوهات المختبر — نقطة الدخول الوحيدة التي يستهلكها
`harness.py` و`lab/tests/*`."""

from __future__ import annotations

from tibyan_lab.scenario import Scenario
from tibyan_lab.scenarios import (
    edge_cases,
    s1_honors_reject,
    s2_id_before_consent,
    s3_continues_after_reject,
    s4_trackers_after_accept_only,
    s5_undisclosed_recipient,
    s6_internal_contradiction,
    s7_unknown_entity,
    s8_stops_after_withdraw,
)

CANONICAL_EIGHT: tuple[Scenario, ...] = (
    s1_honors_reject.SCENARIO,
    s2_id_before_consent.SCENARIO,
    s3_continues_after_reject.SCENARIO,
    s4_trackers_after_accept_only.SCENARIO,
    s5_undisclosed_recipient.SCENARIO,
    s6_internal_contradiction.SCENARIO,
    s7_unknown_entity.SCENARIO,
    s8_stops_after_withdraw.SCENARIO,
)

ADDITIONAL_SCENARIOS: tuple[Scenario, ...] = (edge_cases.SCENARIO,)

ALL_SCENARIOS: tuple[Scenario, ...] = CANONICAL_EIGHT + ADDITIONAL_SCENARIOS

_BY_ID = {s.scenario_id: s for s in ALL_SCENARIOS}
if len(_BY_ID) != len(ALL_SCENARIOS):
    raise AssertionError("scenario_id مكرَّر في tibyan_lab.scenarios.registry")


def get(scenario_id: str) -> Scenario:
    return _BY_ID[scenario_id]


__all__ = ["ADDITIONAL_SCENARIOS", "ALL_SCENARIOS", "CANONICAL_EIGHT", "get"]
