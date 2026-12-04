"""CON-04/CON-06 (B22) — the consent-state x event-type comparison matrix
and the reject-persistence check.

Catalog source (Analysis 1 §2.3, "د) حالات الموافقة (CON)"):
  CON-04 | إعادة التحميل بعد الرفض (ثبات القرار) | B   | R2
  CON-06 | مصفوفة المقارنة (حدث × حالة)          | B/W | R2

CON-06's cell vocabulary is copied literally from Analysis/Detailed
Analysis 6.txt §7.7.7 ("مصفوفة حالات الموافقة (R2)"):

| حالة الخلية         | الرمز والنص                | المعنى |
|---------------------|-----------------------------|--------|
| مرصود               | «رُصد (k/n)»                 | وُجدت الظاهرة في k من n جلسات صالحة |
| غير مرصود           | «لم يُرصد (k جلسات)»          | لا تعني «غير موجود» |
| غير مختبَر          | «لم تُختبر هذه الحالة»        | مثل: لا لافتة، أو الرفض غير متاح |
| جلسة غير صالحة      | «جلسة غير صالحة: [السبب]»     | جدار آلي، أو قرار غير مُتحقَّق منه |
| خارج نطاق الادعاء   | «لا يدحض ولا يثبت»            | `after_accept` لادعاء `CONSENT_REQUIRED` |

"التمييز بين «لم يُرصد» و«لم يُختبر» إلزامي (هو لب الإحجام)." — the
not_observed/not_tested distinction is mandatory and is the whole point of
epistemic restraint (G1); this module enforces it structurally (a row/state
combination resolves to exactly one of the five cell states below, never
silently defaulted to "not_observed" when no session for that state exists
at all).

Rows are "phenomena" (Analysis 5 §6.4's own grouping: target_etld1 x
event_type x sorted identifier classes), matching `core.event_analysis.
phenomenon_key`'s own non-consent_state component — not individual claims
(Analysis 6 §7.7.7 offers "rows: phenomena OR claims (toggle)"; this module
builds the richer phenomena-keyed matrix only, the claim-keyed toggle is
not built this phase, `doc/DECISIONS.md#D-ENG-B22-*`).

CON-04 ("ثبات الرفض: إعادة التحميل بنفس السياق دون مسح التخزين" — Analysis
2 "Preliminary analysis.txt") is a pure comparison of one row's
`after_reject` cell against its `reload_after_reject` cell: a phenomenon
absent right after rejection that then appears after a same-context reload
is the one real persistence failure this check can flag; every other
combination is reported "honored" or, when either cell is not populated
with real session data yet, "cannot_determine" (G1, never guessed).

**E3 scope note** (`doc/DECISIONS.md#D-ENG-B22-1`): Analysis names E3
("مؤتمِت الموافقة", scanner-side consent-banner click automation, Analysis
4 §5.5) as the mechanism that would produce real `after_reject`/
`reload_after_reject`/`after_accept` sessions against a live banner on an
arbitrary target. R2-SCOPE.md's own B22 row only asks for "BEH جزئياً
لمصفوفة حدث×حالة الكاملة" (BEH data, already real since B24) — it does not
ask this phase to build E3. This module is therefore a pure derivation over
whatever consent-state-labeled evidence already exists: on the real
pipeline today that is `before`/`after_reject` only (the existing
query-string stand-in from B19/B20); `reload_after_reject`/`after_accept`
correctly render as the closed `not_tested` cell state, which is itself one
of the five states Analysis defines, not a bug or a fabricated row
(`doc/OPEN_QUESTIONS.md#83`).

Pure domain code: no I/O, no clock, no randomness (G6) — enforced by the
`domain-is-pure` import-linter contract.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from tibyan.domain.predicates import CONDITION_CANDIDATE_STATES

# R2 scope: `after_withdraw` is explicitly R3 in the catalog
# ("CON-05 سحب الموافقة | R3") — never a matrix column this phase.
MATRIX_STATES: tuple[str, ...] = ("before", "after_reject", "reload_after_reject", "after_accept")

CELL_STATES: frozenset[str] = frozenset(
    {"observed", "not_observed", "not_tested", "invalid_session", "out_of_claim_scope"}
)

INVALID_REASON_BOT_WALL = "bot_wall"
INVALID_REASON_DECISION_UNCONFIRMED = "decision_unconfirmed"
_INVALID_REASONS: frozenset[str] = frozenset(
    {INVALID_REASON_BOT_WALL, INVALID_REASON_DECISION_UNCONFIRMED}
)

PERSISTENCE_HONORED = "honored"
PERSISTENCE_RECURRED = "recurred"
PERSISTENCE_CANNOT_DETERMINE = "cannot_determine"
_PERSISTENCE_OUTCOMES: frozenset[str] = frozenset(
    {PERSISTENCE_HONORED, PERSISTENCE_RECURRED, PERSISTENCE_CANNOT_DETERMINE}
)

_UNAVAILABLE_CELL_STATES: frozenset[str] = frozenset(
    {"not_tested", "invalid_session", "out_of_claim_scope"}
)


@dataclass(frozen=True)
class SessionFacts:
    """One capture session labelled with the consent state it ran under
    (`evid.sessions`/`evid.events.consent_state`). `decision_verified` is
    `None` when the state has no pre-consent decision to confirm (e.g.
    `before`) — only an explicit `False` (E3's `AUTOMATION_FAILED`/
    equivalent, Analysis 4 §5.5ج) makes the session invalid on that ground.
    """

    session_id: str
    consent_state: str
    bot_wall: bool = False
    decision_verified: bool | None = None

    def invalid_reason(self) -> str | None:
        if self.bot_wall:
            return INVALID_REASON_BOT_WALL
        if self.decision_verified is False:
            return INVALID_REASON_DECISION_UNCONFIRMED
        return None

    @property
    def valid(self) -> bool:
        return self.invalid_reason() is None


@dataclass(frozen=True)
class PhenomenonObservation:
    """One real observation: the phenomenon identified by `row_key`
    (target_etld1 x event_type x sorted identifier classes, matching
    `core.event_analysis.phenomenon_key`'s non-consent_state component) was
    seen in `session_id`, which ran under `consent_state`.
    """

    row_key: str
    session_id: str
    consent_state: str


@dataclass(frozen=True)
class MatrixCell:
    consent_state: str
    cell_state: str
    observed_sessions: int = 0
    valid_sessions: int = 0
    invalid_reasons: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        if self.cell_state not in CELL_STATES:
            raise ValueError(f"{self.cell_state!r} is not one of {sorted(CELL_STATES)}")
        if not self.invalid_reasons <= _INVALID_REASONS:
            raise ValueError(f"invalid_reasons must be a subset of {sorted(_INVALID_REASONS)}")


MatrixRow = dict[str, MatrixCell]
Matrix = dict[str, MatrixRow]


def build_consent_matrix(
    *,
    condition_type: str,
    sessions: Sequence[SessionFacts],
    observations: Sequence[PhenomenonObservation],
    states: Sequence[str] = MATRIX_STATES,
) -> Matrix:
    """Build the full phenomenon x consent_state matrix (CON-06).

    `condition_type` decides which columns are even in scope for this
    claim (`tibyan.domain.predicates.CONDITION_CANDIDATE_STATES`, the same
    closed mapping the gate's predicate evaluator already uses — DRY, no
    second definition of "which states matter for CONSENT_REQUIRED"):
    an out-of-scope column (e.g. `after_accept` for a `CONSENT_REQUIRED`
    claim) is always `out_of_claim_scope`, regardless of what sessions
    exist for it.
    """
    candidate_states = CONDITION_CANDIDATE_STATES.get(condition_type, frozenset(states))

    sessions_by_state: dict[str, list[SessionFacts]] = {}
    for s in sessions:
        sessions_by_state.setdefault(s.consent_state, []).append(s)

    observed_session_ids: dict[tuple[str, str], set[str]] = {}
    row_keys: set[str] = set()
    for o in observations:
        row_keys.add(o.row_key)
        observed_session_ids.setdefault((o.row_key, o.consent_state), set()).add(o.session_id)

    matrix: Matrix = {}
    for row_key in sorted(row_keys):
        row: MatrixRow = {}
        for state in states:
            if state not in candidate_states:
                row[state] = MatrixCell(consent_state=state, cell_state="out_of_claim_scope")
                continue

            state_sessions = sessions_by_state.get(state, [])
            if not state_sessions:
                row[state] = MatrixCell(consent_state=state, cell_state="not_tested")
                continue

            valid_sessions = [s for s in state_sessions if s.valid]
            if not valid_sessions:
                reasons = frozenset(
                    r for s in state_sessions if (r := s.invalid_reason()) is not None
                )
                row[state] = MatrixCell(
                    consent_state=state, cell_state="invalid_session", invalid_reasons=reasons
                )
                continue

            valid_ids = {s.session_id for s in valid_sessions}
            hit_ids = observed_session_ids.get((row_key, state), set()) & valid_ids
            if hit_ids:
                row[state] = MatrixCell(
                    consent_state=state,
                    cell_state="observed",
                    observed_sessions=len(hit_ids),
                    valid_sessions=len(valid_ids),
                )
            else:
                row[state] = MatrixCell(
                    consent_state=state,
                    cell_state="not_observed",
                    observed_sessions=0,
                    valid_sessions=len(valid_ids),
                )
        matrix[row_key] = row
    return matrix


@dataclass(frozen=True)
class PersistenceCheckResult:
    row_key: str
    outcome: str
    reason: str

    def __post_init__(self) -> None:
        if self.outcome not in _PERSISTENCE_OUTCOMES:
            raise ValueError(f"{self.outcome!r} is not one of {sorted(_PERSISTENCE_OUTCOMES)}")


def check_reject_persistence(matrix: Matrix) -> list[PersistenceCheckResult]:
    """CON-04: for every row, compare the `after_reject` cell against the
    `reload_after_reject` cell. The only real persistence failure this
    check can flag is a phenomenon that was absent right after rejection
    but appears once the same context is reloaded — every other
    combination is `honored` (including "still present after reload",
    which is not a NEW failure this specific check is responsible for) or
    `cannot_determine` when either cell lacks real session data.
    """
    results: list[PersistenceCheckResult] = []
    for row_key in sorted(matrix):
        row = matrix[row_key]
        after_reject = row.get("after_reject")
        reload_cell = row.get("reload_after_reject")
        if after_reject is None or reload_cell is None:
            results.append(
                PersistenceCheckResult(row_key, PERSISTENCE_CANNOT_DETERMINE, "column_missing")
            )
            continue
        if after_reject.cell_state in _UNAVAILABLE_CELL_STATES:
            results.append(
                PersistenceCheckResult(
                    row_key, PERSISTENCE_CANNOT_DETERMINE, "after_reject_not_available"
                )
            )
            continue
        if reload_cell.cell_state in _UNAVAILABLE_CELL_STATES:
            results.append(
                PersistenceCheckResult(
                    row_key, PERSISTENCE_CANNOT_DETERMINE, "reload_not_available"
                )
            )
            continue
        if after_reject.cell_state == "not_observed" and reload_cell.cell_state == "observed":
            results.append(
                PersistenceCheckResult(
                    row_key, PERSISTENCE_RECURRED, "absent_after_reject_present_after_reload"
                )
            )
        elif after_reject.cell_state == "observed" and reload_cell.cell_state == "not_observed":
            results.append(
                PersistenceCheckResult(
                    row_key, PERSISTENCE_HONORED, "present_after_reject_absent_after_reload"
                )
            )
        elif after_reject.cell_state == "not_observed" and reload_cell.cell_state == "not_observed":
            results.append(PersistenceCheckResult(row_key, PERSISTENCE_HONORED, "absent_in_both"))
        else:
            results.append(PersistenceCheckResult(row_key, PERSISTENCE_HONORED, "present_in_both"))
    return results


__all__ = [
    "CELL_STATES",
    "INVALID_REASON_BOT_WALL",
    "INVALID_REASON_DECISION_UNCONFIRMED",
    "MATRIX_STATES",
    "PERSISTENCE_CANNOT_DETERMINE",
    "PERSISTENCE_HONORED",
    "PERSISTENCE_RECURRED",
    "Matrix",
    "MatrixCell",
    "MatrixRow",
    "PersistenceCheckResult",
    "PhenomenonObservation",
    "SessionFacts",
    "build_consent_matrix",
    "check_reject_persistence",
]
