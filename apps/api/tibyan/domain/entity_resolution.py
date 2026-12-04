"""ENT-02/05/06 (`doc/phases/R2-SCOPE.md#B21`, Analysis 1 §2.3's ENT catalog
row: "تهيئة سجل الجهات من Tracker Radar/Disconnect؛ تقاطع المصادر لرفع الثقة
لـVerified؛ اقتراح النموذج للهوية (Inferred فقط)").

Pure, format-agnostic logic only — no file I/O, no PostgreSQL. The
source-specific parsing of Disconnect's `services.json`/Tracker Radar's
`entities/*.json` lives in `tibyan.adapters.db.entity_seed` (I/O); this
module only knows about the already-parsed `RawEntitySourceRecord` shape.

**ENT-02 (seeding):** `merge_entity_sources` groups raw per-source entity
records into one registry row per real-world entity. Grouping key is
**domain overlap**, not name equality — Disconnect and Tracker Radar often
name the same company differently ("Google" vs "Google LLC"), but a shared
`etld1` in both sources' domain lists is real, structural evidence that
they describe the same entity (a union-find over domains, same technique
`tibyan.domain.graph` already uses for connecting facts that share a key).

**ENT-05 (cross-source intersection -> Verified):** a merged group gets
`confidence="verified"` only when real rows from **two or more distinct**
`source_name` values contributed to it — i.e. two independent catalogs
agree this is the same entity. A group backed by only one source stays
`confidence="documented"` (Analysis 3 §4.5.2's own comment: "`verified`
يتطلب مصدرين مستقلين على الأقل"). Never invented: this module only ever
raises confidence from facts actually present in the input records, never
from a single source's own say-so.

**ENT-06 (model suggestion for an unmatched domain):** `resolve_audit_entity`
takes an optional LLM-proposed category string for a domain with **no**
registry match at all. Per I4 ("جهة Inferred/Unknown لا تدخل Direct/
Potential") and the Analysis 4 §5.3.5 note this module's own docstring
reproduces almost verbatim ("يُخزَّن في llm_suggestion وتبقى الثقة
inferred... لا يدخل حكماً أبداً"), this path can **never** produce
`confidence` above `"inferred"`, never sets `registry_entity_id`, and the
suggestion is carried only as an opaque, clearly-labelled `llm_suggestion`
payload — never as a fabricated registry row. I3 is respected the same
way the module as a whole respects it: nothing here invents an entity name
or legal reference; a model's free-text guess is stored as a guess, not
promoted to fact.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

#: Closed vocabulary from `taxonomy/entity-category.schema.json`
#: (`ref.entity_categories`, I17) — nothing here may ever invent a code
#: outside this set.
ENTITY_CATEGORY_CODES: frozenset[str] = frozenset(
    {
        "analytics",
        "advertising",
        "social",
        "cmp",
        "payment",
        "tag_manager",
        "error_monitoring",
        "ab_testing",
        "customer_support",
        "cdn_infrastructure",
        "fonts_media",
        "other_documented",
    }
)

#: Direct, literal definitional mapping only (same conservative technique
#: as `doc/DECISIONS.md#D-ENG-B3-6`: a source category name is mapped to a
#: closed-vocabulary code only when the two names describe the same thing
#: by definition, never a judgement call). Anything not listed here —
#: including Disconnect's own "FingerprintingInvasive"/"FingerprintingGeneral"/
#: "Anti-fraud"/"Cryptomining"/"Email"/"EmailAggressive"/"Content", none of
#: which has a literal closed-vocabulary equivalent — falls back to
#: `"other_documented"` rather than being guessed at (I6: this module never
#: surfaces a source's own risk-flavoured category label as-is; it maps to
#: the closed vocabulary or discloses "other_documented", nothing else).
DISCONNECT_CATEGORY_HINT_MAP: Mapping[str, str] = {
    "advertising": "advertising",
    "analytics": "analytics",
    "social": "social",
    "consentmanagers": "cmp",
}

DEFAULT_ENTITY_CATEGORY = "other_documented"


def map_category_hint(hint: str | None) -> str:
    """A source's free-text category hint -> the closed `ref.entity_categories`
    vocabulary. Falls back to `DEFAULT_ENTITY_CATEGORY` for anything not a
    literal, unambiguous match — never invents a new mapping."""
    if hint is None:
        return DEFAULT_ENTITY_CATEGORY
    return DISCONNECT_CATEGORY_HINT_MAP.get(hint.strip().lower(), DEFAULT_ENTITY_CATEGORY)


def slugify(name: str) -> str:
    """`ref.entities.slug` (`text UNIQUE NOT NULL`) from a free-text entity
    display name: lowercase, non-alphanumerics collapsed to `-`, trimmed.
    Pure and deterministic — the same name always yields the same slug,
    which is what lets `merge_entity_sources` compare slugs for stability
    across runs without re-deriving a numeric id."""
    out: list[str] = []
    prev_dash = False
    for ch in name.strip().lower():
        if ch.isalnum():
            out.append(ch)
            prev_dash = False
        elif not prev_dash:
            out.append("-")
            prev_dash = True
    slug = "".join(out).strip("-")
    return slug or "unknown-entity"


@dataclass(frozen=True)
class RawEntitySourceRecord:
    """One real row as a source actually describes it — e.g. one Disconnect
    `services.json` category entry, or one Tracker Radar `entities/*.json`
    file. `domains` is the source's own `etld1`-ish property list, never
    invented beyond what the source literally lists."""

    source_name: str
    entity_name: str
    domains: frozenset[str]
    category_hint: str | None = None


@dataclass(frozen=True)
class MergedEntityRecord:
    """One row ready for `ref.entities`/`ref.entity_domains`/
    `ref.entity_sources` (ENT-02), already carrying its ENT-05 confidence."""

    slug: str
    display_name: str
    domains: frozenset[str]
    category: str
    confidence: str  # 'documented' | 'verified' (ref.entity_conf)
    sources: tuple[str, ...] = field(default_factory=tuple)


def merge_entity_sources(records: Sequence[RawEntitySourceRecord]) -> list[MergedEntityRecord]:
    """ENT-02 + ENT-05. Groups raw per-source records into merged entities by
    domain overlap (union-find), then marks each group `verified` iff >= 2
    distinct `source_name`s contributed to it, else `documented`. Output is
    sorted by slug for a deterministic, testable result independent of
    input order."""
    if not records:
        return []

    # Union-find over record indices, keyed by shared domains.
    parent = list(range(len(records)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i: int, j: int) -> None:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[rj] = ri

    domain_owner: dict[str, int] = {}
    for idx, rec in enumerate(records):
        for d in rec.domains:
            owner = domain_owner.get(d)
            if owner is None:
                domain_owner[d] = idx
            else:
                union(owner, idx)

    groups: dict[int, list[int]] = {}
    for idx in range(len(records)):
        groups.setdefault(find(idx), []).append(idx)

    merged: list[MergedEntityRecord] = []
    for member_idxs in groups.values():
        members = [records[i] for i in member_idxs]
        all_domains: frozenset[str] = frozenset().union(*(m.domains for m in members))
        distinct_sources = tuple(sorted({m.source_name for m in members}))
        confidence = "verified" if len(distinct_sources) >= 2 else "documented"
        # Deterministic display name: longest, then alphabetically-first name.
        display_name = sorted(
            {m.entity_name for m in members}, key=lambda n: (-len(n), n)
        )[0]
        category = DEFAULT_ENTITY_CATEGORY
        for m in members:
            mapped = map_category_hint(m.category_hint)
            if mapped != DEFAULT_ENTITY_CATEGORY:
                category = mapped
                break
        merged.append(
            MergedEntityRecord(
                slug=slugify(display_name),
                display_name=display_name,
                domains=all_domains,
                category=category,
                confidence=confidence,
                sources=distinct_sources,
            )
        )

    merged = sorted(merged, key=lambda m: (m.slug, -len(m.domains)))

    # `ref.entities.slug` is globally UNIQUE — two *different* real-world
    # entities (distinct domain groups) can still collide on `slugify()`
    # (e.g. punctuation-only name differences). Deterministically
    # disambiguate by appending a stable numeric suffix, largest domain
    # group keeping the bare slug, rather than ever dropping a real,
    # domain-overlap-confirmed group silently.
    seen: dict[str, int] = {}
    deduped: list[MergedEntityRecord] = []
    for merged_rec in merged:
        n = seen.get(merged_rec.slug, 0)
        seen[merged_rec.slug] = n + 1
        deduped.append(
            merged_rec if n == 0 else _with_slug(merged_rec, f"{merged_rec.slug}-{n + 1}")
        )

    return sorted(deduped, key=lambda m: m.slug)


def _with_slug(rec: MergedEntityRecord, slug: str) -> MergedEntityRecord:
    return MergedEntityRecord(
        slug=slug,
        display_name=rec.display_name,
        domains=rec.domains,
        category=rec.category,
        confidence=rec.confidence,
        sources=rec.sources,
    )


@dataclass(frozen=True)
class RegistryEntityRow:
    """What the worker stage fetched from `ref.entities` JOIN
    `ref.entity_domains` for one observed `etld1` (I/O already done by the
    caller; this is just the fact shape `resolve_audit_entity` consumes)."""

    entity_id: str
    slug: str
    confidence: str  # ref.entity_conf value already stored on the registry row


@dataclass(frozen=True)
class EntityResolution:
    """Ready for `INSERT INTO core.audit_entities (... registry_entity_id,
    confidence, resolution_basis, llm_suggestion ...)`."""

    registry_entity_id: str | None
    confidence: str
    resolution_basis: str  # 'registry' | 'intersection' | 'llm_suggestion' | 'none'
    llm_suggestion: dict[str, str] | None


def resolve_audit_entity(
    matched: RegistryEntityRow | None,
    *,
    llm_suggested_category: str | None = None,
) -> EntityResolution:
    """ENT-02 (registry hit) / ENT-05 (the hit's own confidence already
    reflects cross-source intersection, surfaced here via
    `resolution_basis="intersection"`) / ENT-06 (no hit at all, only a
    model's free-text guess for an otherwise-unknown domain).

    `resolution_basis` names *how* the registry row (if any) came to be
    verified, not a second independent check performed here: `"registry"`
    for a direct hit whose own stored confidence is `documented` (or looser),
    `"intersection"` when that stored confidence is already `verified`
    (i.e. ENT-05 raised it at seed time) — documented as an explicit
    engineering reading in `doc/DECISIONS.md#D-ENG-B21-2` since Analysis
    does not spell out the `core.audit_entities.resolution_basis` CHECK's
    four values field-by-field.

    I4/ENT-06: when `matched is None`, confidence can only ever be
    `"inferred"` (a category was suggested) or `"unknown"` (nothing at
    all) — never `"documented"`/`"verified"`, and `registry_entity_id`
    stays `None` either way. This is the one invariant this function
    cannot be called in a way that breaks: there is no branch that sets
    both `registry_entity_id is None` and `confidence` to anything but
    `"inferred"`/`"unknown"`.
    """
    if matched is not None:
        basis = "intersection" if matched.confidence == "verified" else "registry"
        return EntityResolution(
            registry_entity_id=matched.entity_id,
            confidence=matched.confidence,
            resolution_basis=basis,
            llm_suggestion=None,
        )

    if llm_suggested_category is not None:
        category = map_category_hint(llm_suggested_category)
        return EntityResolution(
            registry_entity_id=None,
            confidence="inferred",
            resolution_basis="llm_suggestion",
            llm_suggestion={
                "suggested_category": category,
                "basis": "model_suggestion_unverified",
            },
        )

    return EntityResolution(
        registry_entity_id=None,
        confidence="unknown",
        resolution_basis="none",
        llm_suggestion=None,
    )
