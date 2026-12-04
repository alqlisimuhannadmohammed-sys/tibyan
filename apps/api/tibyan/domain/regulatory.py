"""REG-01/02/03 (`doc/phases/R2-SCOPE.md#B16`, Analysis 1 §2.3's own REG
catalog; the deterministic linkage described literally in Analysis 2
§3.3.x area ("مخطط الربط: (claim_type | event_pattern | observation_type)
-> [topic_ids]، وكل topic_id -> [legal_ref_ids] يدوياً، بنص حرفي ومصدر
وتاريخ تحقق") and Analysis 6 §7.7.9 ("الصلة التنظيمية")'s exact display
rules — copied as literally as a typed, testable, pure Python module
allows, the same discipline `tibyan.domain.coverage`/`tibyan.domain.graph`
already follow.

**What this computes, and what it deliberately does not:**

- `match_topic_ids` is the deterministic `ref.topic_map` lookup itself
  (REG-02): given a claim's `condition_type` (the one closed-vocabulary
  claim field whose literal code value — `CONSENT_REQUIRED` — is the only
  concrete regulatory pairing Analysis 3 §4.7.2's own worked example gives,
  `"regulatory_relevance": [{"topic": "consent", ...}]`), it returns every
  `topic_id` whose `ref.topic_map` row has `pattern_kind='claim_type'` and
  `pattern_code` equal to that condition code. This is a pure set lookup —
  no judgement, no verdict, nothing that could ever raise or lower a
  `core.verdicts.verdict`/`ceiling` value (I16 only governs *that* value;
  this module never touches it).
- `resolve_regulatory_relevance` (REG-03) then joins each matched topic
  against whatever `ref.legal_refs` rows exist for it *today*. Because
  `ref.legal_refs.verified_by`/`verified_at` are `NOT NULL` at the schema
  level (`apps/api/migrations/sql/0001_ref.sql`), a row simply cannot exist
  in that table unless a human has already verified it — there is no
  `pending_human_verification` *column* to filter on here; the DB itself
  structurally forbids an unverified row from ever reaching this function.
  A topic with zero matching refs is returned with an **empty** `refs`
  tuple rather than being dropped — Analysis 6 §7.7.9's own required
  empty-state text ("لا مرجع منظّم موثّق بعد لهذا الموضوع في قاعدتنا") is
  rendered by the caller (web layer) *because* the topic is still present,
  just ref-less; dropping it here would silently hide that a topic was
  matched at all.
- **B16 follow-up (this session) — `pending_owner_review` review gate:**
  `LegalRefFact.pending_owner_review` mirrors the new
  `ref.legal_refs.pending_owner_review` column (migration
  `0014_legal_refs_pending_review`). A ref flagged `pending_owner_review=
  True` is filtered out at the very top of `resolve_regulatory_relevance`
  (and therefore also out of `rows_to_persist`, which calls it) — treated
  identically to the topic having **zero** documented references for both
  display and persistence. It never reaches a user as a citation and it
  never reaches `core.verdict_legal_refs` (the table `core.verdicts`'s own
  evidence graph joins against), regardless of how literal/well-sourced its
  excerpt looks, until a human owner reviews the row and sets the column to
  `False`. This exists because this session introduces an AI-assisted-fetch
  seeding path whose `verified_by` is an honest machine-generated marker
  string, not a human name — see `doc/DECISIONS.md#D-ENG-B16-5`.
- Deliberately NOT built here (disclosed, not invented): `event_pattern`/
  `observation_type` pattern-kind matching. `ref.topic_map`'s own CHECK
  constraint allows both, and Analysis 2 §3.16.3(4) names a concrete
  second topic ("نقل البيانات خارج المملكة" / international transfer,
  tied to the `GEO_INDICATOR` observation type) — but `core.observations`
  carries an explicit schema-level comment forbidding any FK to/from
  `core.verdicts` (I18: "لا تدخل الأحكام ولا التغطية"). Linking an
  observation-sourced topic into a verdict's `regulatory_relevance` would
  need a new mechanism that keeps that linkage structurally outside the
  verdict/evidence graph, which this phase does not design (tracked in
  `doc/OPEN_QUESTIONS.md`, not silently done halfway).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

CLAIM_TYPE_PATTERN_KIND = "claim_type"


@dataclass(frozen=True)
class TopicMapFact:
    """One row of `ref.topic_map` (pattern_kind, pattern_code, topic_id)."""

    pattern_kind: str
    pattern_code: str
    topic_id: str


@dataclass(frozen=True)
class LegalRefFact:
    """One row of `ref.legal_refs`. `verified_by`/`verified_at NOT NULL`
    (0001_ref.sql) guarantee a non-empty verification record exists, but —
    since this session's AI-assisted-fetch seeding path (B16 follow-up) can
    populate `verified_by` with a machine-generated marker rather than a
    human name — `pending_owner_review` (0014, below) is the real signal
    of whether a human owner has actually reviewed this specific row."""

    legal_ref_id: str
    topic_id: str
    law_name: str
    article_ref: str | None
    excerpt: str
    source_url: str | None
    verified_at: str
    # B16 follow-up (this session): default False preserves every existing
    # caller/test's implicit assumption (pre-dating this column) that a
    # `LegalRefFact` it builds represents an already-reviewed reference.
    # The real DB column this mirrors defaults to True instead (new rows
    # must be reviewed before they count) — `tibyan.worker.stages` always
    # reads and passes the real column value explicitly, never relying on
    # this Python-side default.
    pending_owner_review: bool = False


@dataclass(frozen=True)
class RegulatoryRefResolved:
    legal_ref_id: str
    law_name: str
    article_ref: str | None
    excerpt: str
    source_url: str | None
    verified_at: str


@dataclass(frozen=True)
class RegulatoryTopicResolved:
    """One matched topic. `refs == ()` means "matched, but no documented
    reference yet" — Analysis 6 §7.7.9's required fixed phrase, never a
    reason to omit the topic entirely."""

    topic_id: str
    refs: tuple[RegulatoryRefResolved, ...]


@dataclass(frozen=True)
class VerdictLegalRefRow:
    """A row ready for `INSERT INTO core.verdict_legal_refs` — the frozen,
    verdict-time snapshot of an official excerpt (`excerpt_snapshot`),
    deliberately never re-read live even if the source `ref.legal_refs`
    row is later superseded (`superseded_by`)."""

    verdict_id: str
    legal_ref_id: str
    topic_id: str
    excerpt_snapshot: str


def match_topic_ids(condition_type: str, topic_map: Sequence[TopicMapFact]) -> tuple[str, ...]:
    """REG-02: the deterministic `(claim condition) -> [topic_ids]` lookup.
    Pure, order-independent input, sorted deterministic output (never
    depends on `topic_map`'s iteration order, which a DB query gives no
    guarantee over)."""
    matched = {
        fact.topic_id
        for fact in topic_map
        if fact.pattern_kind == CLAIM_TYPE_PATTERN_KIND and fact.pattern_code == condition_type
    }
    return tuple(sorted(matched))


def resolve_regulatory_relevance(
    condition_type: str,
    topic_map: Sequence[TopicMapFact],
    legal_refs: Sequence[LegalRefFact],
) -> tuple[RegulatoryTopicResolved, ...]:
    """REG-03: matched topics (REG-02) joined against whatever verified
    `ref.legal_refs` rows exist for each, today. Sorted deterministically
    by `topic_id`, and within a topic by `legal_ref_id` — so two calls with
    the same facts (in any input order) always produce byte-identical
    output, which both the persistence stage and the API-read path below
    rely on.

    **Review gate (B16 follow-up, this session):** any fact with
    `pending_owner_review=True` is dropped before matching even begins —
    it can never appear in the returned `refs`, and a topic that would
    otherwise have matched only pending refs comes back with `refs=()`,
    exactly like a topic with zero documented references at all (see the
    module docstring)."""
    topic_ids = match_topic_ids(condition_type, topic_map)
    reviewed_refs = [ref for ref in legal_refs if not ref.pending_owner_review]
    by_topic: dict[str, list[LegalRefFact]] = {t: [] for t in topic_ids}
    for ref in reviewed_refs:
        if ref.topic_id in by_topic:
            by_topic[ref.topic_id].append(ref)

    resolved = []
    for topic_id in topic_ids:
        refs = tuple(
            RegulatoryRefResolved(
                legal_ref_id=r.legal_ref_id,
                law_name=r.law_name,
                article_ref=r.article_ref,
                excerpt=r.excerpt,
                source_url=r.source_url,
                verified_at=r.verified_at,
            )
            for r in sorted(by_topic[topic_id], key=lambda r: r.legal_ref_id)
        )
        resolved.append(RegulatoryTopicResolved(topic_id=topic_id, refs=refs))
    return tuple(resolved)


def rows_to_persist(
    verdict_id: str,
    condition_type: str,
    topic_map: Sequence[TopicMapFact],
    legal_refs: Sequence[LegalRefFact],
) -> tuple[VerdictLegalRefRow, ...]:
    """What `tibyan.worker.stages._compute_and_insert_regulatory_relevance`
    should `INSERT INTO core.verdict_legal_refs` for this verdict — one row
    per (matched topic, documented ref) pair. Topics with zero refs
    produce zero rows here (the table's `legal_ref_id NOT NULL` FK makes a
    ref-less row impossible by construction) — `resolve_regulatory_relevance`
    is still the one source of truth for *displaying* that ref-less topic,
    computed live by the API rather than persisted."""
    resolved = resolve_regulatory_relevance(condition_type, topic_map, legal_refs)
    rows = [
        VerdictLegalRefRow(
            verdict_id=verdict_id,
            legal_ref_id=ref.legal_ref_id,
            topic_id=topic.topic_id,
            excerpt_snapshot=ref.excerpt,
        )
        for topic in resolved
        for ref in topic.refs
    ]
    return tuple(rows)


def topic_labels_ar(
    topic_ids: Sequence[str], legal_topics: Mapping[str, str]
) -> dict[str, str | None]:
    """REG-03's "لكل موضوع: عنوانه" — the topic's own Arabic label from
    `ref.legal_topics`, or `None` if somehow matched without a catalog row
    (defensive; `ref.topic_map.topic_id` is itself a FK to `ref.legal_topics`
    so this cannot happen against a real database, only in a hand-built
    unit-test fact set)."""
    return {topic_id: legal_topics.get(topic_id) for topic_id in topic_ids}
