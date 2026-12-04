"""BEH-08: مستويات قوة الحدث E0-E3 — Analysis/Detailed Analysis 4.txt §5.6(ج)
("مستوى الدليل E0-E3 (يُكتب في core.event_analysis)"), literal table:

| المستوى | الشرط |
|---|---|
| E0 | اتصال فقط |
| E1 | اتصال بجهة موثَّقة بلا معرّف مؤهَّل، أو معرّف UNKNOWN_HIGH_ENTROPY،
     أو جسم غير قابل للقراءة |
| E2 | PERSISTENT_USER_ID في طلب إلى طرف ثالث (معامل أو رأس أو جسم،
     أو كوكي طرف ثالث مُرسَل) |
| E3 | E2 مع مزامنة عبر النطاقات أو حقول سلوكية موثقة بالقاموس
     (عنوان الصفحة، أحداث تصفح) في الحدث نفسه |
| NULL | client_blocked (مصدر إضافي معزول هيكلياً، I11) |

Plus the two explicit notes right under that table:
- "مستوى الدليل لا يتأثر بثقة الجهة. ثقة الجهة شرط منفصل في البوابة (I4)." —
  `entity_documented` here only ever feeds the E1 "اتصال بجهة موثَّقة بلا
  معرّف مؤهَّل" branch, never raises/lowers E2/E3 on its own.
- "المعرّفات الشبكية (IP وUA) لا تدخل كمعرّفات مكتشفة." — this module never
  reasons about IP/User-Agent; `identifier_classes` is expected to already
  exclude them (that exclusion is `tibyan.domain.identifiers`'s concern, the
  producer of this field — see that module's own docstring).

Pure domain code: no I/O, no clock, no randomness (`domain-is-pure`
import-linter contract). Column shapes match `core.event_analysis`
(`apps/api/migrations/sql/0002_core.sql`): `evidence_level smallint CHECK
(evidence_level BETWEEN 0 AND 3)` (`NULL` = `client_blocked`) and
`level_reasons text[] NOT NULL DEFAULT '{}'`.

**Engineering readings recorded explicitly (Analysis gives the table above
literally, but leaves two real field-level questions unanswered — logged
here and in `doc/DECISIONS.md#D-ENG-B20-*` rather than guessed silently):**

1. E2's "طرف ثالث" (third party) is read as exactly `party_relation ==
   "third_party"` — `first_party_cname` (CNAME-cloaked first party,
   `ref.party_relation`) is deliberately NOT treated as third-party here.
   Analysis does not say how CNAME-cloaking interacts with E0-E3 at all;
   inventing that interaction was judged less honest than leaving it at E0/E1
   (whichever the rest of the facts already produce) and disclosing the gap
   (`doc/OPEN_QUESTIONS.md`).
2. A `PERSISTENT_USER_ID` observed only in a non-third-party event does not
   by itself trigger any of E1/E2/E3 — it falls through to E0 unless some
   other E1 condition (documented entity with no *other* qualifying
   identifier, `UNKNOWN_HIGH_ENTROPY`, or an unreadable body) independently
   holds. This is a literal reading of the table (no row covers that case
   explicitly), not an invented rule.
"""

from __future__ import annotations

from dataclasses import dataclass, field

PARTY_RELATIONS: frozenset[str] = frozenset(
    {"third_party", "first_party", "first_party_cname", "unknown"}
)
PAYLOAD_STATUSES: frozenset[str] = frozenset(
    {"readable", "unreadable", "not_captured", "blocked"}
)

# Reason codes this module emits on `level_reasons` — free text (no closed
# taxonomy schema names this list, unlike `identifier_class`/`detection`),
# kept short, deterministic and English/machine-code (I6-safe: no score word).
REASON_CONNECTION_ONLY = "connection_only"
REASON_DOCUMENTED_ENTITY_NO_QUALIFYING_IDENTIFIER = "documented_entity_no_qualifying_identifier"
REASON_UNKNOWN_HIGH_ENTROPY_IDENTIFIER = "unknown_high_entropy_identifier"
REASON_UNREADABLE_BODY = "unreadable_body"
REASON_PERSISTENT_USER_ID_THIRD_PARTY = "persistent_user_id_third_party"
REASON_CROSS_DOMAIN_SYNC = "cross_domain_sync"
REASON_DOCUMENTED_BEHAVIORAL_FIELDS = "documented_behavioral_fields"
REASON_CLIENT_BLOCKED = "client_blocked"


@dataclass(frozen=True)
class EventStrengthFacts:
    """The per-event fact set `classify_event_strength` needs. Field names
    match real `evid.events`/`core.event_analysis` columns (or values this
    module's companion `tibyan.domain.identifiers` produces) wherever a
    direct column exists, so a future worker stage can build this straight
    from SQL rows with no extra mapping layer.
    """

    party_relation: str  # ref.party_relation: third_party|first_party|first_party_cname|unknown
    client_blocked: bool = False  # evid.events.client_blocked (structurally isolated addition, I11)
    payload_status: str = "readable"  # evid.events.payload_status
    entity_documented: bool = False  # target's E5 entity_conf in {documented, verified}
    identifier_classes: frozenset[str] = field(default_factory=frozenset)
    cross_domain_sync: bool = False
    documented_behavioral_fields_present: bool = False

    def __post_init__(self) -> None:
        if self.party_relation not in PARTY_RELATIONS:
            raise ValueError(f"{self.party_relation!r} is not one of {sorted(PARTY_RELATIONS)}")
        if self.payload_status not in PAYLOAD_STATUSES:
            raise ValueError(f"{self.payload_status!r} is not one of {sorted(PAYLOAD_STATUSES)}")


@dataclass(frozen=True)
class EventStrengthResult:
    evidence_level: int | None  # 0-3, or None = client_blocked
    level_reasons: tuple[str, ...]

    def __post_init__(self) -> None:
        if self.evidence_level is not None and not (0 <= self.evidence_level <= 3):
            raise ValueError("evidence_level must be between 0 and 3, or None")


def classify_event_strength(facts: EventStrengthFacts) -> EventStrengthResult:
    """Classify one event's evidence strength per the literal E0-E3 table.

    Priority order (matches the table's own top-to-bottom reading: `NULL`
    first, then checks E2/E3's `PERSISTENT_USER_ID`-to-third-party condition,
    then E1's three alternatives, else E0):
    """
    if facts.client_blocked:
        return EventStrengthResult(None, (REASON_CLIENT_BLOCKED,))

    has_persistent_id = "PERSISTENT_USER_ID" in facts.identifier_classes
    if has_persistent_id and facts.party_relation == "third_party":
        e3_reasons: list[str] = []
        if facts.cross_domain_sync:
            e3_reasons.append(REASON_CROSS_DOMAIN_SYNC)
        if facts.documented_behavioral_fields_present:
            e3_reasons.append(REASON_DOCUMENTED_BEHAVIORAL_FIELDS)
        if e3_reasons:
            return EventStrengthResult(
                3, (REASON_PERSISTENT_USER_ID_THIRD_PARTY, *e3_reasons)
            )
        return EventStrengthResult(2, (REASON_PERSISTENT_USER_ID_THIRD_PARTY,))

    e1_reasons: list[str] = []
    if facts.payload_status == "unreadable":
        e1_reasons.append(REASON_UNREADABLE_BODY)
    if "UNKNOWN_HIGH_ENTROPY" in facts.identifier_classes:
        e1_reasons.append(REASON_UNKNOWN_HIGH_ENTROPY_IDENTIFIER)
    if facts.entity_documented and not facts.identifier_classes:
        e1_reasons.append(REASON_DOCUMENTED_ENTITY_NO_QUALIFYING_IDENTIFIER)
    if e1_reasons:
        return EventStrengthResult(1, tuple(e1_reasons))

    return EventStrengthResult(0, (REASON_CONNECTION_ONLY,))


__all__ = [
    "PARTY_RELATIONS",
    "PAYLOAD_STATUSES",
    "REASON_CLIENT_BLOCKED",
    "REASON_CONNECTION_ONLY",
    "REASON_CROSS_DOMAIN_SYNC",
    "REASON_DOCUMENTED_BEHAVIORAL_FIELDS",
    "REASON_DOCUMENTED_ENTITY_NO_QUALIFYING_IDENTIFIER",
    "REASON_PERSISTENT_USER_ID_THIRD_PARTY",
    "REASON_UNKNOWN_HIGH_ENTROPY_IDENTIFIER",
    "REASON_UNREADABLE_BODY",
    "EventStrengthFacts",
    "EventStrengthResult",
    "classify_event_strength",
]
