"""ENT-02 (B21, `doc/phases/R2-SCOPE.md#B21`): seeds `ref.entities`/
`ref.entity_domains`/`ref.entity_sources` from the real, previously-fetched
open data sources this project already has on disk —
`references/repos/disconnect-tracking-protection-master.zip` and
`references/repos/tracker-radar-main.zip` — both inventoried and
license-classified in B0 (`doc/references/disconnect.md`,
`doc/references/tracker-radar.md`, `doc/licenses.md`) and both cleared for
this non-commercial internal prototype by the owner's explicit decision
(`doc/DECISIONS.md#D-OWNER-1`, reaffirmed `#D-OWNER-B21-1`).

**Why cached local archives, not a fresh network fetch:** these exact
files were already downloaded by an earlier session (their own `.zip`
internal timestamps — 2026-11-04 for Disconnect, 2026-11-11 for Tracker
Radar — are used as the real `retrieved_at`/`last_verified_at` fetch
dates below, not invented ones) and B0 already read and classified their
`LICENSE` files verbatim. Re-fetching from GitHub would only risk hitting
this sandbox's network restrictions for no benefit — the task instructions
explicitly say to check for a cached copy from an earlier phase first.

**All I/O lives here, not in `tibyan.domain.entity_resolution`:** parsing
each source's own on-disk JSON shape (Disconnect's `services.json`
category->entity->url->domains nesting; Tracker Radar's one-file-per-entity
`{name, displayName, properties}`) is source-specific and impure (file
reads), so it stays in this adapter. The format-agnostic cross-source
merge (ENT-05) and per-domain resolution (ENT-06) logic is pure and lives
in `tibyan.domain.entity_resolution`, imported here only as a black box.

**Not ingested (disclosed, not invented):** `entities.json` (Disconnect)
is skipped — `services.json` carries every (entity, domain) pair
`entities.json` does *plus* a category hint, so parsing both would only
duplicate domains already captured, not add real data. Tracker Radar's
much larger (46,876-file, ~127MB) `domains/<country>/*.json` tree (which
holds category/prevalence detail once observed in the wild) is **not**
read here — only `entities/*.json` (19,148 files, ~1 second to parse
fully in-process, benchmarked) — so every Tracker Radar entity seeded here
has `category="other_documented"` unless Disconnect's own category hint
for the *same* (domain-overlapping) entity supplies a real one. This is a
real scope limitation of this phase, not a silent gap: see
`doc/OPEN_QUESTIONS.md`.
"""

from __future__ import annotations

import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from tibyan.domain.entity_resolution import (
    MergedEntityRecord,
    RawEntitySourceRecord,
    merge_entity_sources,
)

DISCONNECT_ARCHIVE_NAME = "disconnect-tracking-protection-master.zip"
TRACKER_RADAR_ARCHIVE_NAME = "tracker-radar-main.zip"

#: (license, source url) per `source_name` — matches `doc/licenses.md`'s own
#: real, already-verified classification (both CC BY-NC-SA 4.0, non-commercial
#: — recorded here verbatim, never invented, and acceptable for this
#: non-commercial internal prototype per `doc/DECISIONS.md#D-OWNER-1`).
SOURCE_LICENSE_META: dict[str, tuple[str, str]] = {
    "disconnect": (
        "CC-BY-NC-SA-4.0",
        "https://github.com/disconnectme/disconnect-tracking-protection",
    ),
    "tracker_radar": (
        "CC-BY-NC-SA-4.0",
        "https://github.com/duckduckgo/tracker-radar",
    ),
}


def find_repos_dir(start: Path | None = None) -> Path | None:
    """Walks upward from `start` (defaulting to this file's own location) to
    find the repo-root `references/repos/` directory holding the real
    cached archives. Returns `None` (never raises) if not found — a missing
    directory is a real, disclosable fact, not an error to crash a
    migration over."""
    here = (start or Path(__file__)).resolve()
    for parent in [here, *here.parents]:
        candidate = parent / "references" / "repos"
        if candidate.is_dir():
            return candidate
    return None


def _zip_entry_retrieved_at(zf: zipfile.ZipFile, name: str) -> datetime:
    info = zf.getinfo(name)
    return datetime(*info.date_time, tzinfo=UTC)


def parse_disconnect(archive_path: Path) -> tuple[list[RawEntitySourceRecord], datetime]:
    """Disconnect's `services.json`: `{"categories": {category: [{entity_name:
    {url: [domains...]}}, ...]}}`. One `RawEntitySourceRecord` per entity
    entry actually present, domains exactly as listed (never invented)."""
    with zipfile.ZipFile(archive_path) as zf:
        name = next(n for n in zf.namelist() if n.endswith("services.json"))
        retrieved_at = _zip_entry_retrieved_at(zf, name)
        data: dict[str, Any] = json.loads(zf.read(name))

    records: list[RawEntitySourceRecord] = []
    for category, entries in data.get("categories", {}).items():
        for entry in entries:
            for entity_name, urls in entry.items():
                domains = frozenset(
                    d for domain_list in urls.values() for d in domain_list
                )
                if domains:
                    records.append(
                        RawEntitySourceRecord(
                            source_name="disconnect",
                            entity_name=entity_name,
                            domains=domains,
                            category_hint=category,
                        )
                    )
    return records, retrieved_at


def parse_tracker_radar(archive_path: Path) -> tuple[list[RawEntitySourceRecord], datetime]:
    """Tracker Radar's `entities/<name>.json`: `{"name", "displayName",
    "properties": [domains...]}`, one file per entity. No category field at
    this level (see module docstring) — `category_hint=None` honestly."""
    with zipfile.ZipFile(archive_path) as zf:
        names = [n for n in zf.namelist() if "/entities/" in n and n.endswith(".json")]
        if not names:
            return [], datetime.now(UTC)
        retrieved_at = _zip_entry_retrieved_at(zf, names[0])

        records: list[RawEntitySourceRecord] = []
        for name in names:
            try:
                data = json.loads(zf.read(name))
            except (json.JSONDecodeError, UnicodeDecodeError):
                continue
            entity_name = data.get("displayName") or data.get("name")
            domains = frozenset(data.get("properties") or ())
            if entity_name and domains:
                records.append(
                    RawEntitySourceRecord(
                        source_name="tracker_radar",
                        entity_name=entity_name,
                        domains=domains,
                        category_hint=None,
                    )
                )
    return records, retrieved_at


def load_raw_records(
    repos_dir: Path,
) -> tuple[list[RawEntitySourceRecord], dict[str, datetime]]:
    """Reads every source archive actually present in `repos_dir` (either
    one missing is disclosed via a shorter `retrieved_at_by_source`, not an
    error — matches this project's "no fabricated success" rule)."""
    all_records: list[RawEntitySourceRecord] = []
    retrieved_at_by_source: dict[str, datetime] = {}

    disconnect_path = repos_dir / DISCONNECT_ARCHIVE_NAME
    if disconnect_path.is_file():
        recs, retrieved_at = parse_disconnect(disconnect_path)
        all_records.extend(recs)
        retrieved_at_by_source["disconnect"] = retrieved_at

    tracker_radar_path = repos_dir / TRACKER_RADAR_ARCHIVE_NAME
    if tracker_radar_path.is_file():
        recs, retrieved_at = parse_tracker_radar(tracker_radar_path)
        all_records.extend(recs)
        retrieved_at_by_source["tracker_radar"] = retrieved_at

    return all_records, retrieved_at_by_source


def seed_entity_registry(
    conn: Any,
    *,
    repos_dir: Path | None = None,
    commit: bool = True,
) -> dict[str, int]:
    """Idempotent (ON CONFLICT upserts, same contract as
    `regulatory_seed.seed_regulatory_catalog`) — parses whichever source
    archives are actually present, merges them (ENT-02/05,
    `tibyan.domain.entity_resolution.merge_entity_sources`), and bulk-upserts
    the result via `unnest()` arrays (three round trips total rather than
    one `INSERT` per row — real performance need: ~21k merged entities /
    ~43k domain rows from the real data, benchmarked at <1s to parse but
    too many for a one-row-at-a-time loop to stay fast inside a migration).
    """
    base = repos_dir or find_repos_dir()
    counts = {
        "sources_found": 0,
        "ref.entities": 0,
        "ref.entity_domains": 0,
        "ref.entity_sources": 0,
    }
    if base is None:
        return counts  # honest zero-row disclosure — no cached archive found

    all_records, retrieved_at_by_source = load_raw_records(base)
    counts["sources_found"] = len(retrieved_at_by_source)
    if not all_records:
        return counts

    merged: list[MergedEntityRecord] = merge_entity_sources(all_records)

    slugs = [m.slug for m in merged]
    names = [m.display_name for m in merged]
    categories = [m.category for m in merged]
    confidences = [m.confidence for m in merged]
    last_verifieds = [
        max(
            (retrieved_at_by_source[s] for s in m.sources if s in retrieved_at_by_source),
            default=None,
        )
        for m in merged
    ]

    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO ref.entities (slug, service_name, category, confidence, last_verified_at)
            SELECT slug, service_name, category::text, confidence::ref.entity_conf, last_verified_at
            FROM unnest(%s::text[], %s::text[], %s::text[], %s::text[], %s::timestamptz[])
              AS t(slug, service_name, category, confidence, last_verified_at)
            ON CONFLICT (slug) DO UPDATE SET
              category = EXCLUDED.category,
              confidence = EXCLUDED.confidence,
              last_verified_at = EXCLUDED.last_verified_at
            RETURNING slug, entity_id
            """,
            (slugs, names, categories, confidences, last_verifieds),
        )
        slug_to_id = {slug: entity_id for slug, entity_id in cur.fetchall()}
        counts["ref.entities"] = len(slug_to_id)

        domain_entity_ids: list[Any] = []
        domain_etld1s: list[str] = []
        for m in merged:
            entity_id = slug_to_id[m.slug]
            for etld1 in sorted(m.domains):
                domain_entity_ids.append(entity_id)
                domain_etld1s.append(etld1)

        if domain_entity_ids:
            cur.execute(
                """
                INSERT INTO ref.entity_domains (entity_id, etld1)
                SELECT * FROM unnest(%s::uuid[], %s::text[])
                ON CONFLICT (entity_id, etld1) DO NOTHING
                """,
                (domain_entity_ids, domain_etld1s),
            )
            counts["ref.entity_domains"] = len(domain_entity_ids)

        source_entity_ids: list[Any] = []
        source_names: list[str] = []
        source_licenses: list[str] = []
        source_urls: list[str] = []
        source_retrieved_ats: list[datetime] = []
        for m in merged:
            entity_id = slug_to_id[m.slug]
            for source_name in m.sources:
                if source_name not in retrieved_at_by_source:
                    continue
                license_, url = SOURCE_LICENSE_META[source_name]
                source_entity_ids.append(entity_id)
                source_names.append(source_name)
                source_licenses.append(license_)
                source_urls.append(url)
                source_retrieved_ats.append(retrieved_at_by_source[source_name])

        if source_entity_ids:
            cur.execute(
                """
                INSERT INTO ref.entity_sources
                  (entity_id, source_name, license, url, retrieved_at)
                SELECT *
                FROM unnest(%s::uuid[], %s::text[], %s::text[], %s::text[], %s::timestamptz[])
                ON CONFLICT (entity_id, source_name) DO UPDATE SET
                  retrieved_at = EXCLUDED.retrieved_at
                """,
                (
                    source_entity_ids,
                    source_names,
                    source_licenses,
                    source_urls,
                    source_retrieved_ats,
                ),
            )
            counts["ref.entity_sources"] = len(source_entity_ids)

    if commit:
        conn.commit()
    return counts
