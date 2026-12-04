"""BEH-06 + BEH-07: E4 محلّل المعرّفات — Analysis/Detailed Analysis 4.txt
§5.6(ب), literal algorithm (priority order, quoted in full in this module's
tests and in `doc/DECISIONS.md#D-ENG-B20-*`):

```text
لكل قيمة v (name, scope_host, source_kind, value_fp, len, entropy, charset):

1. اسم معروف في ref.known_identifier_names (له مصدر)  → الصنف المسجَّل (detection += known_name)
2. غير ذلك: مرشّح فقط إذا len >= MIN_LEN و entropy >= MIN_ENT
   و charset في {hex, base64url, alnum, mixed}
   (القيم المبدئية تُعايَر في LAB وعلى عينة استكشافية، ولا تُرفع بها مستوى الدليل وحدها)
3. للمرشّح، أنماط القيمة عبر الجلسات من نفس الحالة:
   a. ثابتة داخل الجلسة (>= 2 ملاحظة بزمنين مختلفين) و مختلفة بين الجلسات المستقلة -> user-specific
      شرط الاستمرار: الكوكي/localStorage بصلاحية تتجاوز الجلسة، أو نفس value_fp ظهرت في
      تخزين دائم، أو ثبتت بعد reload داخل الجلسة
      تحقق الشرطان -> PERSISTENT_USER_ID (detection += two_session)
      لم يتحقق الاستمرار -> UNKNOWN_HIGH_ENTROPY
   b. ثابتة بين الجلسات المستقلة وعالية الإنتروبيا -> UNKNOWN_HIGH_ENTROPY مع
      detail.stable_across_sessions (لا تُصنَّف NOT_IDENTIFIER أبداً)
   c. متغيرة داخل الجلسة بين طلب وآخر -> NOT_IDENTIFIER (nonce/طابع زمني) ما لم يُطابق اسماً معروفاً
4. قيمة منخفضة الإنتروبيا ثابتة (علم، لغة، إصدار) -> NOT_IDENTIFIER
5. مزامنة: نفس value_fp لدى >= 2 نطاق eTLD+1 مختلفين (غير الطرف الأول وغير الـ CMP)
   داخل الجلسة -> cluster_fp، detection += cross_domain
```

§5.6(أ) is explicit about *where* each half runs: "في scanner: سمات القيم
فقط (5.4د). في worker: كل التصنيف، لأنه يعتمد على القواميس المرجعية
والمقارنة بين الجلسات." — `tibyan_scanner.redaction.FpKeyScope` (already
real since B7) is the scanner half (`value_fp`/`value_len`/
`entropy_millibits`/`charset_class`); this module is the worker half this
sentence describes, and it has never existed before this phase.

Pure domain code: no I/O, no clock, no randomness (`domain-is-pure`
import-linter contract). Column/enum shapes match `core.identifier_findings`
(`apps/api/migrations/sql/0002_core.sql`) and the closed vocabularies in
`packages/schemas/src/schema/taxonomy/identifier-{class,detection}.schema.json`
byte-for-byte — inlined here as frozensets (same "no generated-package
import in domain" style `tibyan.domain.contradictions` already established)
rather than imported from `tibyan_schemas`, which `tibyan.domain` modules
never depend on.

**Engineering readings recorded explicitly (`doc/DECISIONS.md#D-ENG-B20-*`,
`doc/ASSUMPTIONS.md`), because Analysis's own algorithm above still leaves
real field-level gaps a literal transcription cannot resolve on its own:**

1. **"قيمة v" is read as one (name, scope_host, source_kind) *slot*,
   re-observed possibly many times across sessions** — `value_fp` is an
   *attribute* of each observation of that slot, not part of its identity.
   This is what makes "ثابتة داخل الجلسة"/"مختلفة بين الجلسات" meaningful
   (comparing the slot's value_fp across observations), and is the only
   reading under which step 3's "stability"/"variability" language parses.
2. **`known_names` (step 1) is an exact-match lookup**, not a pattern/regex
   matcher — `ref.known_identifier_names.name_pattern` may be richer in a
   real seeded table, but no pattern syntax is specified anywhere in
   Analysis, and the table itself is unseeded today (Open Cookie Database
   import is a separate, not-yet-cleared licensing item, same class of gap
   as B21/ENT — `doc/OPEN_QUESTIONS.md`). The caller passes whatever mapping
   it has; an empty mapping (the honest default until that import lands)
   simply means step 1 never matches, which is correct, not broken.
3. **Non-candidate, non-known-name slots (step 2 fails, step 1 doesn't
   match) emit no `IdentifierFinding` at all**, rather than a `NOT_IDENTIFIER`
   row with an invented `detection` method — `core.identifier_findings.
   detection` is `CHECK (cardinality(detection) >= 1)`, and step 4's
   "قيمة منخفضة الإنتروبيا ثابتة... -> NOT_IDENTIFIER" names no detection
   method for that branch. Inventing one (e.g. a `"low_entropy"` detection
   code that is not in the closed `identifier-detection.schema.json`
   enum, I17) was judged worse than simply not persisting uninteresting
   values — this table exists to record identifiers *of interest*.
4. **Only one slot-level stability test is run per slot**: if the slot's
   value_fp is constant across every session that has >=2 timestamped
   observations, and *any* two distinct `session_label`s disagree, it is
   "user-specific" (3a). If every `session_label` that has >=2 observations
   is internally stable but two *different* `session_label`s nonetheless
   observed *different* value_fp only because exactly one of them never
   repeated an observation, this module conservatively still requires
   >=2 within-session observations to call that session "stable" — a
   session with only one observation contributes no stability evidence
   either way and is not used for the across-session comparison.
5. **"غير الطرف الأول وغير الـ CMP" (step 5) is read as the caller-supplied
   `excluded_from_sync` flag** — this module does not itself decide
   first-party/CMP status (that is `party_relation`/consent-management
   classification, a separate concern); the caller marks which
   observations to exclude from cross-domain sync comparison.
6. **Cross-domain sync (step 5) only augments slots that already produced
   a finding via steps 1-3** (i.e. it adds `cross_domain` to an existing
   finding's `detection` and sets `cluster_fp`) — it does not, by itself,
   manufacture a finding for an otherwise-excluded non-candidate value.
   Analysis's "detection += cross_domain" phrasing (an *addition* to an
   existing detection set) reads naturally this way.
7. **`MIN_LEN`/`MIN_ENT` are initial, calibratable placeholders** — Analysis
   says so explicitly ("القيم المبدئية تُعايَر في LAB وعلى عينة استكشافية").
   `DEFAULT_MIN_LEN`/`DEFAULT_MIN_ENTROPY_MILLIBITS` below are a first,
   reasonable, disclosed guess (same posture as `tibyan.domain.segmentation`
   `DEFAULT_MAX_CHARS`/`doc/ASSUMPTIONS.md#A33`), not a calibrated value —
   both are caller-overridable keyword arguments for exactly that reason.
8. **"الجلستان المستقلتان... تؤخذان من نفس الحالة"**: this module does not
   infer "same state" from `session_label` strings (e.g. that `baseline#1`
   and `baseline#2` are comparable while `reject#1` is not) — the *caller*
   is expected to pass only observations already filtered to one consent
   state's session set when it wants a literal "two independent sessions,
   same state" comparison. Mixing session labels from different states in
   one call will still run the same stability logic, just without that
   guarantee — disclosed, not silently special-cased.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

IDENTIFIER_CLASSES: frozenset[str] = frozenset(
    {
        "PERSISTENT_USER_ID",
        "SESSION_ID",
        "SECURITY_TOKEN",
        "CONSENT_RECORD",
        "LOAD_BALANCER",
        "PREFERENCE",
        "UNKNOWN_HIGH_ENTROPY",
        "NOT_IDENTIFIER",
    }
)
DETECTION_METHODS: frozenset[str] = frozenset(
    {"known_name", "two_session", "entropy", "cross_domain"}
)
CANDIDATE_CHARSETS: frozenset[str] = frozenset({"hex", "base64url", "alnum", "mixed"})
KNOWN_NAME_KINDS: frozenset[str] = frozenset({"cookie", "param", "storage"})

# Disclosed, calibratable initial thresholds — see docstring point 7.
DEFAULT_MIN_LEN = 16
DEFAULT_MIN_ENTROPY_MILLIBITS = 40_000  # 40 bits total (not per-byte)

_SOURCE_KIND_TO_KNOWN_KIND: dict[str, str] = {
    "response_set_cookie": "cookie",
    "cookie_jar": "cookie",
    "local_storage": "storage",
    "session_storage": "storage",
    "request_query": "param",
    "request_header": "param",
    "request_body": "param",
}


@dataclass(frozen=True)
class IdentifierObservationFacts:
    """One real or test-built observation of a (name, scope_host,
    source_kind) slot. Field names match real `evid.value_observations`
    columns 1:1 (`apps/api/migrations/sql/0003_evid.sql`) wherever a direct
    column exists."""

    name: str
    scope_host: str
    source_kind: str  # evid.value_observations.source_kind (7 closed values)
    session_label: str  # e.g. "baseline#1" — one evid.sessions instance
    t_ms: int
    value_fp: bytes
    value_len: int
    entropy_millibits: int
    charset_class: str
    target_etld1: str
    excluded_from_sync: bool = False  # first-party or CMP-management traffic
    durable_storage: bool = False  # cookie/localStorage outliving the session
    reload_within_session: bool = False  # observed again after an in-session reload


@dataclass(frozen=True)
class IdentifierFinding:
    name: str
    scope_host: str
    source_kind: str
    identifier_class: str
    detection: frozenset[str]
    cluster_fp: bytes | None = None
    detail: dict[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.identifier_class not in IDENTIFIER_CLASSES:
            raise ValueError(
                f"{self.identifier_class!r} is not one of {sorted(IDENTIFIER_CLASSES)}"
            )
        if not self.detection:
            raise ValueError("detection must be non-empty (core.identifier_findings CHECK)")
        if not self.detection <= DETECTION_METHODS:
            raise ValueError(
                f"{sorted(self.detection - DETECTION_METHODS)} not in {sorted(DETECTION_METHODS)}"
            )


def _slot_key(o: IdentifierObservationFacts) -> tuple[str, str, str]:
    return (o.name, o.scope_host, o.source_kind)


def _group_by_slot(
    observations: Sequence[IdentifierObservationFacts],
) -> dict[tuple[str, str, str], list[IdentifierObservationFacts]]:
    groups: dict[tuple[str, str, str], list[IdentifierObservationFacts]] = {}
    for o in observations:
        groups.setdefault(_slot_key(o), []).append(o)
    return groups


def _is_candidate(
    slot_obs: Sequence[IdentifierObservationFacts], *, min_len: int, min_entropy_millibits: int
) -> bool:
    return any(
        o.value_len >= min_len
        and o.entropy_millibits >= min_entropy_millibits
        and o.charset_class in CANDIDATE_CHARSETS
        for o in slot_obs
    )


def _session_stable_value_fp(
    session_obs: Sequence[IdentifierObservationFacts],
) -> tuple[bool, bytes | None]:
    """Step 3's "ثابتة داخل الجلسة (>= 2 ملاحظة بزمنين مختلفين)" for one
    session's observations of a slot. Returns `(is_stable, value_fp)`:
    a session with fewer than two distinct timestamps contributes no
    evidence (`is_stable=False`, docstring point 4); two-or-more
    observations at different `t_ms` are "stable" only if they all share the
    same `value_fp` (an observed change disqualifies the session, feeding
    3c once *any* session shows that)."""
    distinct_t = {o.t_ms for o in session_obs}
    if len(distinct_t) < 2:
        return False, None
    fps = {o.value_fp for o in session_obs}
    if len(fps) == 1:
        return True, next(iter(fps))
    return False, None  # varied within the session -> 3c territory


def _varies_within_any_session(
    by_session: Mapping[str, list[IdentifierObservationFacts]],
) -> bool:
    for session_obs in by_session.values():
        distinct_t = {o.t_ms for o in session_obs}
        if len(distinct_t) >= 2 and len({o.value_fp for o in session_obs}) > 1:
            return True
    return False


def classify_identifiers(
    observations: Sequence[IdentifierObservationFacts],
    *,
    known_names: Mapping[tuple[str, str], str] | None = None,
    min_len: int = DEFAULT_MIN_LEN,
    min_entropy_millibits: int = DEFAULT_MIN_ENTROPY_MILLIBITS,
) -> list[IdentifierFinding]:
    """The full E4 §5.6(ب) algorithm (steps 1-5), applied per
    (name, scope_host, source_kind) slot — see docstring points 1-8 for the
    exact engineering readings behind every branch below. Deterministic:
    results depend only on the input, never on dict/set iteration order
    (output is built slot-by-slot in a stable, caller-order-following pass,
    then cross-domain sync is applied as a final, order-independent overlay).
    """
    known_names = known_names or {}
    slots = _group_by_slot(observations)
    findings_by_slot: dict[tuple[str, str, str], IdentifierFinding] = {}

    # Preserve first-seen slot order for deterministic output ordering.
    slot_order = list(dict.fromkeys(_slot_key(o) for o in observations))

    for slot_key in slot_order:
        slot_obs = slots[slot_key]
        name, scope_host, source_kind = slot_key

        # Step 1: known name.
        known_kind = _SOURCE_KIND_TO_KNOWN_KIND.get(source_kind)
        known_class = known_names.get((known_kind, name)) if known_kind else None
        if known_class is not None:
            findings_by_slot[slot_key] = IdentifierFinding(
                name=name,
                scope_host=scope_host,
                source_kind=source_kind,
                identifier_class=known_class,
                detection=frozenset({"known_name"}),
            )
            continue

        # Step 2: candidate gate.
        if not _is_candidate(
            slot_obs, min_len=min_len, min_entropy_millibits=min_entropy_millibits
        ):
            continue  # step 4 (NOT_IDENTIFIER, non-candidate) -> no row (docstring point 3)

        # Step 3c: value varies within some single session -> NOT_IDENTIFIER.
        by_session: dict[str, list[IdentifierObservationFacts]] = {}
        for o in slot_obs:
            by_session.setdefault(o.session_label, []).append(o)
        if _varies_within_any_session(by_session):
            findings_by_slot[slot_key] = IdentifierFinding(
                name=name,
                scope_host=scope_host,
                source_kind=source_kind,
                identifier_class="NOT_IDENTIFIER",
                detection=frozenset({"entropy"}),
            )
            continue

        # Step 3a/3b: compare each session's stable value_fp across sessions.
        stable_fps_by_session: dict[str, bytes] = {}
        for session_label, session_obs in by_session.items():
            is_stable, fp = _session_stable_value_fp(session_obs)
            if is_stable and fp is not None:
                stable_fps_by_session[session_label] = fp

        distinct_stable_fps = set(stable_fps_by_session.values())
        has_continuity = any(o.durable_storage or o.reload_within_session for o in slot_obs)

        if len(distinct_stable_fps) >= 2:
            # 3a: differs between independent sessions.
            if has_continuity:
                findings_by_slot[slot_key] = IdentifierFinding(
                    name=name,
                    scope_host=scope_host,
                    source_kind=source_kind,
                    identifier_class="PERSISTENT_USER_ID",
                    detection=frozenset({"two_session"}),
                )
            else:
                findings_by_slot[slot_key] = IdentifierFinding(
                    name=name,
                    scope_host=scope_host,
                    source_kind=source_kind,
                    identifier_class="UNKNOWN_HIGH_ENTROPY",
                    detection=frozenset({"entropy"}),
                )
            continue

        if len(distinct_stable_fps) == 1:
            # 3b: stable, same value, across every independent session that
            # has stability evidence — never NOT_IDENTIFIER.
            findings_by_slot[slot_key] = IdentifierFinding(
                name=name,
                scope_host=scope_host,
                source_kind=source_kind,
                identifier_class="UNKNOWN_HIGH_ENTROPY",
                detection=frozenset({"entropy"}),
                detail={"stable_across_sessions": True},
            )
            continue

        # No session produced stability evidence at all (every session had
        # <2 observations) — disclosed fallback, docstring point 4/8.
        findings_by_slot[slot_key] = IdentifierFinding(
            name=name,
            scope_host=scope_host,
            source_kind=source_kind,
            identifier_class="UNKNOWN_HIGH_ENTROPY",
            detection=frozenset({"entropy"}),
            detail={"insufficient_session_evidence": True},
        )

    # Step 5: cross-domain sync overlay (docstring points 5-6).
    fp_to_etld1s: dict[bytes, set[str]] = {}
    fp_to_slots: dict[bytes, set[tuple[str, str, str]]] = {}
    for o in observations:
        if o.excluded_from_sync:
            continue
        fp_to_etld1s.setdefault(o.value_fp, set()).add(o.target_etld1)
        fp_to_slots.setdefault(o.value_fp, set()).add(_slot_key(o))

    for value_fp, etld1s in fp_to_etld1s.items():
        if len(etld1s) < 2:
            continue
        for slot_key in fp_to_slots[value_fp]:
            existing = findings_by_slot.get(slot_key)
            if existing is None:
                continue  # docstring point 6: never manufactures a finding on its own
            findings_by_slot[slot_key] = IdentifierFinding(
                name=existing.name,
                scope_host=existing.scope_host,
                source_kind=existing.source_kind,
                identifier_class=existing.identifier_class,
                detection=existing.detection | {"cross_domain"},
                cluster_fp=value_fp,
                detail=existing.detail,
            )

    return [findings_by_slot[k] for k in slot_order if k in findings_by_slot]


__all__ = [
    "CANDIDATE_CHARSETS",
    "DEFAULT_MIN_ENTROPY_MILLIBITS",
    "DEFAULT_MIN_LEN",
    "DETECTION_METHODS",
    "IDENTIFIER_CLASSES",
    "KNOWN_NAME_KINDS",
    "IdentifierFinding",
    "IdentifierObservationFacts",
    "classify_identifiers",
]
