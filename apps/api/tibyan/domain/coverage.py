"""Evidence Coverage (EVD-07) — Analysis/Detailed Analysis 5.txt §6.12's
"final formulas" (`## 6.12 تغطية الأدلة (الصيغ النهائية)`), copied as
literally as a typed, testable Python module allows, exactly like
`tibyan.domain.gates` does for §6.6/§6.8.

**What this measures, per §6.12's own definition** ("تقيس التغطية قابلية
التحقق لا الامتثال" — "coverage measures *verifiability*, not
*compliance*"): these are fractions (`num`/`den`), never a composite score,
never a percentage with a colour, and `den == 0` is always rendered
"لا ينطبق" ("not applicable"), never 0% or 100% (I6 — see
`doc/CHANGELOG.md`/`CLAUDE.md`'s own ban on any score/rating/grade/risk
field; a coloured fraction would be exactly that in disguise).

Pure domain code: no I/O, no clock, no randomness, no framework import (G6
"الحكم دالة نقية") — enforced by the `domain-is-pure` import-linter
contract, same as every other module in this package. This module's output
(`CoverageRow`) is designed to be inserted into `core.coverage`
(`apps/api/migrations/sql/0002_core.sql`, built in B3, never written to
until this phase — `doc/OPEN_QUESTIONS.md#43`/B13) unmodified; the acceptance
test (`apps/api/tests/db/test_coverage_pipeline.py`) round-trips real
pipeline data through a real PostgreSQL `core.coverage` row to prove it.

**Honest scope note for this phase (B13), not a silent simplification:**
§6.12.2/§6.12.3's full exclusion list for event/identity coverage is
`from_challenge_page`, `CONSENT_RECORD` after the consent decision,
`client_blocked`, and `payload_status='blocked'`. Of these four, only the
last two have a real, populated data source anywhere in the pipeline today
(`evid.events.client_blocked`/`payload_status`, both real columns written
by `tibyan.adapters.db.evidence_ingest` from B7's real captures) —
`from_challenge_page` needs bot-wall detection (BEH-11, not built: no
Chromium, `doc/OPEN_QUESTIONS.md#33/#48`) and the `CONSENT_RECORD`
exclusion needs `core.identifier_findings` populated with a real
`identifier_class` per observed value (not built: `doc/OPEN_QUESTIONS.md#34`,
"`ingest` لا يزال يغطي ثلاثة أشكال فقط"). This module accepts only the two
exclusions it can apply for real (`EventFact.client_blocked`/
`EventFact.payload_blocked`) and the caller (`tibyan.worker.stages`)
discloses the other two explicitly in `detail["not_yet_excludable"]` on
every row it writes — never pretending they were applied when the data to
apply them does not exist yet.

Similarly, `core.event_analysis.party_relation` (the "real" first/third
party classification column) is never populated by any worker stage today
(`doc/OPEN_QUESTIONS.md#34` again) — this module instead takes the
classification already derived once upstream by the caller (comparing an
event's `target_etld1` against the audited site's own `etld1`, the same
simplification `run_enrich_entities` already makes — see that function's
own docstring in `tibyan.worker.stages`), passed in as `EventFact.is_first_party`
rather than re-deriving it from a table nobody writes.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

_DOCUMENTED_OR_ABOVE = ("documented", "verified")
_SCOPES = ("all", "zero_action")


@dataclass(frozen=True)
class CoverageRow:
    """One row shaped exactly like `core.coverage`'s columns (minus
    `audit_id`/`ruleset_version`, which the caller already has). `den == 0`
    is a valid, expected value ("لا ينطبق" at render time, never a
    fabricated 0% or 100%) — never special-cased away here."""

    metric: str  # claim | event | identity
    scope: str  # all | zero_action
    verif_class: str | None  # A | B | None
    num: int
    den: int
    detail: dict[str, object]

    def __post_init__(self) -> None:
        if self.num < 0 or self.den < 0 or self.num > self.den:
            raise ValueError(
                f"invalid coverage fraction num={self.num} den={self.den} "
                "(core.coverage's own fraction_valid CHECK would reject this too)"
            )


@dataclass(frozen=True)
class ClaimFact:
    """The two fields §6.12.1's `claim_coverage` formula actually reads
    per claim: its verifiability class (A/B/C/D) and the kind of verdict
    the gate (`tibyan.domain.gates.decide_forward`) reached for it, already
    recorded on `core.verdicts.verdict` — this module never re-derives the
    verdict itself, only counts what the gate already decided.
    """

    verifiability: str  # A | B | C | D
    verdict: str  # one of the six closed verdict kinds


@dataclass(frozen=True)
class EventFact:
    """The subset of one `evid.events` row (plus its resolved entity
    confidence) §6.12.2/§6.12.3 need, after the upstream party-relation
    simplification this module's docstring discloses."""

    target_etld1: str
    is_first_party: bool
    in_zero_window: bool
    client_blocked: bool
    payload_blocked: bool  # payload_status == 'blocked'
    entity_confidence: str  # ref.entity_conf: unknown|inferred|documented|verified


_NOT_YET_EXCLUDABLE = ("from_challenge_page", "consent_record_after_decision")


def _is_excluded(e: EventFact) -> bool:
    return e.client_blocked or e.payload_blocked


def _external(events: Sequence[EventFact]) -> list[EventFact]:
    """§6.12.2/§6.12.3's `E_ext`: external (non-first-party) events, in
    valid sessions, after the real exclusions this phase can apply."""
    return [e for e in events if not e.is_first_party and not _is_excluded(e)]


def compute_claim_coverage(claims: Sequence[ClaimFact]) -> list[CoverageRow]:
    """§6.12.1 — three rows: the main aggregate (`verif_class=None`, always
    `scope='all'` per `core.coverage`'s `claim_scope` CHECK) plus one row
    per verifiability class actually present among A/B (the "تفصيل بحسب
    الفئة" §6.12's own SQL comment calls for). Classes C/D never enter the
    denominator (I13) — their count is disclosed, never hidden, in
    `detail["out_of_scope_cd"]` on the main row, split by which verdict
    kind they actually received (only `ambiguous_disclosure` or
    `insufficient_evidence` are reachable for C/D, per
    `tibyan.domain.gates._non_observable`).
    """
    tested_kinds = {"direct_contradiction", "potential_inconsistency", "consistent"}
    rows: list[CoverageRow] = []
    cd_ambiguous = 0
    cd_insufficient = 0
    main_num = 0
    main_den = 0
    for verif_class in ("A", "B"):
        in_class = [c for c in claims if c.verifiability == verif_class]
        tested = sum(1 for c in in_class if c.verdict in tested_kinds)
        main_num += tested
        main_den += len(in_class)
        rows.append(
            CoverageRow(
                metric="claim", scope="all", verif_class=verif_class,
                num=tested, den=len(in_class), detail={},
            )
        )
    for c in claims:
        if c.verifiability not in ("A", "B"):
            if c.verdict == "ambiguous_disclosure":
                cd_ambiguous += 1
            else:
                cd_insufficient += 1
    main_detail: dict[str, object] = {
        "out_of_scope_cd": cd_ambiguous + cd_insufficient,
        "out_of_scope_cd_ambiguous": cd_ambiguous,
        "out_of_scope_cd_insufficient": cd_insufficient,
    }
    rows.insert(
        0,
        CoverageRow(
            metric="claim", scope="all", verif_class=None,
            num=main_num, den=main_den, detail=main_detail,
        ),
    )
    return rows


def compute_event_coverage(events: Sequence[EventFact]) -> list[CoverageRow]:
    """§6.12.2 — one row per scope (`all`, `zero_action`)."""
    rows: list[CoverageRow] = []
    excluded_client_blocked = sum(1 for e in events if e.client_blocked)
    excluded_payload_blocked = sum(1 for e in events if e.payload_blocked and not e.client_blocked)
    for scope in _SCOPES:
        ext = _external(events)
        if scope == "zero_action":
            ext = [e for e in ext if e.in_zero_window]
        num = sum(1 for e in ext if e.entity_confidence in _DOCUMENTED_OR_ABOVE)
        rows.append(
            CoverageRow(
                metric="event", scope=scope, verif_class=None,
                num=num, den=len(ext),
                detail={
                    "excluded_client_blocked": excluded_client_blocked,
                    "excluded_payload_blocked": excluded_payload_blocked,
                    "not_yet_excludable": list(_NOT_YET_EXCLUDABLE),
                },
            )
        )
    return rows


def compute_identity_coverage(events: Sequence[EventFact]) -> list[CoverageRow]:
    """§6.12.3 — one row per scope, counting distinct external eTLD+1
    domains (not events), same exclusions as event coverage, plus a
    by-confidence breakdown (counts, never a percentage — §6.12.3's own
    "دون نسب")."""
    rows: list[CoverageRow] = []
    for scope in _SCOPES:
        ext = _external(events)
        if scope == "zero_action":
            ext = [e for e in ext if e.in_zero_window]
        best_conf: dict[str, str] = {}
        rank = {"unknown": 0, "inferred": 1, "documented": 2, "verified": 3}
        for e in ext:
            current = best_conf.get(e.target_etld1)
            if current is None or rank[e.entity_confidence] > rank[current]:
                best_conf[e.target_etld1] = e.entity_confidence
        num = sum(1 for conf in best_conf.values() if conf in _DOCUMENTED_OR_ABOVE)
        den = len(best_conf)
        by_confidence = {level: 0 for level in rank}
        for conf in best_conf.values():
            by_confidence[conf] += 1
        detail: dict[str, object] = {
            "by_confidence": by_confidence,
            "not_yet_excludable": list(_NOT_YET_EXCLUDABLE),
        }
        rows.append(
            CoverageRow(
                metric="identity", scope=scope, verif_class=None,
                num=num, den=den, detail=detail,
            )
        )
    return rows


def compute_all_coverage(
    *, claims: Sequence[ClaimFact], events: Sequence[EventFact]
) -> list[CoverageRow]:
    """Every row this phase writes for one audit — `tibyan.worker.stages`'s
    single call site."""
    return [
        *compute_claim_coverage(claims),
        *compute_event_coverage(events),
        *compute_identity_coverage(events),
    ]


__all__ = [
    "ClaimFact",
    "CoverageRow",
    "EventFact",
    "compute_all_coverage",
    "compute_claim_coverage",
    "compute_event_coverage",
    "compute_identity_coverage",
]
