"""Seed ref.taxonomy_terms (and the small ref.* lookup tables) directly from
packages/schemas/src/schema/taxonomy/*.schema.json — the single source of
truth for every closed vocabulary (I17). This module is the *only* place that
is allowed to read those files for seeding purposes; nothing here hand-retypes
a code, a label_ar, or a label_en (CLAUDE.md DRY principle).

Normalized DB taxonomy version
-------------------------------
Each taxonomy/*.schema.json file carries its own ``x_taxonomy.version`` tag
("1.0", "1.1", "1.2", or "1.3"), reflecting when that *file* was last touched
during the design narrative (Analysis 4 §5.13, Analysis 5 §6.13). But
``ref.codes_valid(version, kind, codes)`` requires an *exact* version match,
and both ``core.claims`` and ``core.verdicts`` reference several kinds at once
that carry *different* file-level version tags (e.g. a claim touches
'action'@1.0 and 'vagueness'@1.0, while a verdict touches 'limitation'@1.3 and
'unmet_condition'@1.2 and 'ambiguity_basis'@1.2 — all in the same row).

Rather than inventing a fake incremental migration history, this seed
normalizes every kind into ONE row of ``ref.taxonomy_versions``:
``NORMALIZED_VERSION`` below — the merged taxonomy as shipped in B3,
incorporating every correction C1-C20 that touches a vocabulary. See
doc/DECISIONS.md#D-ENG-B3-TAXVERSION for the full reasoning. A real future
addition of a new code becomes a genuine new version — "1.3" (B31,
`doc/DECISIONS.md#D-OWNER-11`) is the first such real bump since B3, adding
`consent_state_not_tested`/`vantage_unverified` to `limitation-codes.
schema.json` — seeded by a later migration (`0015_seed_taxonomy_b31.py`),
without touching this one (ref.taxonomy_terms is append-only, per
0004_functions_triggers.sql).
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

NORMALIZED_VERSION = "1.3"

# entity-category.schema.json has x_taxonomy.kind == null (it documents that it
# is backed by the dedicated ref.entity_categories table, not a taxonomy_terms
# row — see its own "backing" text). Source: Analysis 4 §5.7 ("الفئات الداعمة
# للبنية... disclosure_expected"); these three are the ones the analysis names
# explicitly as infrastructure-support categories where a bare connection must
# not, by itself, raise a missing_disclosure verdict.
ENTITY_CATEGORIES_NO_DISCLOSURE_EXPECTED = frozenset(
    {"cdn_infrastructure", "fonts_media", "error_monitoring"}
)

# ref.category_recipient_map (C4, Analysis 4 §5.7): "analytics -> ANALYTICS_PROVIDER,
# advertising -> ADVERTISING_PARTNER…" is given as a non-exhaustive example
# ("…") in the source text. The two pairs below are explicit; the rest are
# filled by direct definitional correspondence between the entity_category
# label and the recipient_type label (e.g. 'cmp' *is*, by the recipient-types
# taxonomy's own label, a "مزوّد خدمة (معالج)" / "Service provider (processor)"
# — not an inferred privacy judgment, a restatement of what the category means).
# Flagged for owner review in doc/OPEN_QUESTIONS.md because it goes beyond what
# Analysis 4 §5.7 states verbatim.
CATEGORY_RECIPIENT_MAP: tuple[tuple[str, str], ...] = (
    ("analytics", "ANALYTICS_PROVIDER"),  # explicit in Analysis 4 §5.7
    ("advertising", "ADVERTISING_PARTNER"),  # explicit in Analysis 4 §5.7
    ("social", "SOCIAL_PLATFORM"),  # definitional: "social" <-> "Social platform"
    ("payment", "PAYMENT_PROVIDER"),  # definitional: "payment" <-> "Payment provider"
    ("cmp", "PROCESSOR"),  # definitional: a CMP is a hired service provider
    ("tag_manager", "PROCESSOR"),
    ("error_monitoring", "PROCESSOR"),
    ("ab_testing", "PROCESSOR"),
    ("customer_support", "PROCESSOR"),
    ("cdn_infrastructure", "PROCESSOR"),
    ("fonts_media", "PROCESSOR"),
    ("other_documented", "THIRD_PARTY_GENERIC"),  # definitional: the open catch-all
)

# ref.predicate_specs (C4): only the five rows explicitly given in Analysis 4
# §5.3(e)'s own table ("غير حصرية" — non-exhaustive by the analysis's own
# admission). The other five testable-predicates.schema.json codes
# (P.NO_ID_AFTER_REJECT, P.RECIPIENT_DISCLOSED, P.STOPS_AFTER_WITHDRAW,
# P.NO_CROSS_SITE_ID, P.NO_FINGERPRINTING, P.CONSENT_HONORED) are deliberately
# left unseeded — doc/OPEN_QUESTIONS.md tracks this as pending
# doc/spec/predicate-assignment.md (explicitly promised, not yet written, in
# Analysis 4 §5.3e / §5.17).
PREDICATE_SPECS: tuple[dict[str, Any], ...] = (
    {
        "predicate_id": "P.NO_ID_TO_RECIPIENT",
        "required_level": 2,
        "states_rule": ["before", "after_reject", "reload_after_reject", "after_withdraw"],
        "allowed_classes": ["A", "B"],
    },
    {
        "predicate_id": "P.NO_CONN_BEFORE_CONSENT",
        "required_level": 1,
        "states_rule": ["before"],
        "allowed_classes": ["A", "B"],
    },
    {
        "predicate_id": "P.COOKIE_CATEGORY_DISCLOSED",
        "required_level": 1,
        "states_rule": [
            "before",
            "after_reject",
            "reload_after_reject",
            "after_accept",
            "after_withdraw",
        ],
        "allowed_classes": ["A", "B"],
    },
    # "نفي مطلق + NONE" also maps to P.NO_ID_TO_RECIPIENT at required_level=2,
    # across every state — same predicate id as the first row, just a wider
    # states_rule. Kept as one row (states_rule is the union) rather than two
    # conflicting rows for the same primary key.
    {
        "predicate_id": "P.NONE_TESTABLE",
        "required_level": None,
        "states_rule": [],
        "allowed_classes": [],
    },
)


@dataclass(frozen=True)
class TaxonomyFile:
    path: Path
    title: str
    version: str
    kind: str | None
    backing: str
    terms: tuple[dict[str, str], ...]


def find_taxonomy_dir(start: Path | None = None) -> Path:
    """Locate packages/schemas/src/schema/taxonomy by walking up from here.

    Deliberately does not hardcode a relative ``../../..`` chain: repo layout
    is a fact this function discovers, not one it assumes.
    """
    here = (start or Path(__file__)).resolve()
    for parent in [here, *here.parents]:
        candidate = parent / "packages" / "schemas" / "src" / "schema" / "taxonomy"
        if candidate.is_dir():
            return candidate
    raise FileNotFoundError(
        "packages/schemas/src/schema/taxonomy not found above " + str(here)
    )


def load_taxonomy_files(taxonomy_dir: Path | None = None) -> list[TaxonomyFile]:
    directory = taxonomy_dir or find_taxonomy_dir()
    out: list[TaxonomyFile] = []
    for path in sorted(directory.glob("*.schema.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        x = doc["x_taxonomy"]
        out.append(
            TaxonomyFile(
                path=path,
                title=doc["title"],
                version=x["version"],
                kind=x.get("kind"),
                backing=x.get("backing", ""),
                terms=tuple(x["terms"]),
            )
        )
    return out


def terms_for_taxonomy_terms_table(
    files: Iterable[TaxonomyFile],
) -> list[tuple[str, str, str, str]]:
    """Rows for ref.taxonomy_terms: (kind, code, label_ar, label_en).

    Only files whose x_taxonomy.kind is non-null AND whose backing says
    'ref.taxonomy_terms' are included — the rest are backed by a native
    PostgreSQL ENUM type, a plain CHECK constraint, or (entity-category) a
    dedicated table, exactly as each file's own ``backing`` field documents.
    """
    rows: list[tuple[str, str, str, str]] = []
    for f in files:
        if f.kind is None or "ref.taxonomy_terms" not in f.backing:
            continue
        for term in f.terms:
            rows.append((f.kind, term["code"], term["label_ar"], term["label_en"]))
    return rows


def entity_category_rows(files: Iterable[TaxonomyFile]) -> list[tuple[str, str, str, bool]]:
    for f in files:
        if f.path.stem == "entity-category.schema":
            return [
                (
                    term["code"],
                    term["label_ar"],
                    term["label_en"],
                    term["code"] not in ENTITY_CATEGORIES_NO_DISCLOSURE_EXPECTED,
                )
                for term in f.terms
            ]
    raise FileNotFoundError("entity-category.schema.json not found among taxonomy files")


def seed_all(
    conn: Any, taxonomy_dir: Path | None = None, *, commit: bool = True
) -> dict[str, int]:
    """Run every seed step against an open psycopg (DB-API) connection.

    Idempotent: every INSERT uses ON CONFLICT DO NOTHING, so re-running this
    (e.g. a second migration run, or a test fixture) is safe.
    Returns a count per table, for the migration's own log line / test assertions.

    `commit`: pass False when called from inside an Alembic migration, where
    the enclosing `context.begin_transaction()` already owns the commit —
    committing here too would fight Alembic's own transaction management.
    """
    files = load_taxonomy_files(taxonomy_dir)
    counts: dict[str, int] = {}

    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO ref.taxonomy_versions (version, notes) VALUES (%s, %s) "
            "ON CONFLICT (version) DO NOTHING",
            (
                NORMALIZED_VERSION,
                "Merged taxonomy seeded in B3 from packages/schemas/src/schema/"
                "taxonomy/*.schema.json (see doc/DECISIONS.md#D-ENG-B3-TAXVERSION "
                "for why per-file version tags 1.0/1.1/1.2 are normalized to one "
                "DB version).",
            ),
        )

        term_rows = terms_for_taxonomy_terms_table(files)
        cur.executemany(
            "INSERT INTO ref.taxonomy_terms (version, kind, code, label_ar, label_en) "
            "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (version, kind, code) DO NOTHING",
            [(NORMALIZED_VERSION, kind, code, ar, en) for kind, code, ar, en in term_rows],
        )
        counts["ref.taxonomy_terms"] = len(term_rows)

        cat_rows = entity_category_rows(files)
        cur.executemany(
            "INSERT INTO ref.entity_categories (code, label_ar, label_en, disclosure_expected) "
            "VALUES (%s, %s, %s, %s) ON CONFLICT (code) DO NOTHING",
            cat_rows,
        )
        counts["ref.entity_categories"] = len(cat_rows)

        cur.executemany(
            "INSERT INTO ref.category_recipient_map (category, recipient_type) "
            "VALUES (%s, %s) ON CONFLICT (category, recipient_type) DO NOTHING",
            CATEGORY_RECIPIENT_MAP,
        )
        counts["ref.category_recipient_map"] = len(CATEGORY_RECIPIENT_MAP)

        cur.executemany(
            "INSERT INTO ref.predicate_specs "
            "(predicate_id, required_level, states_rule, allowed_classes) "
            "VALUES (%(predicate_id)s, %(required_level)s, %(states_rule)s, %(allowed_classes)s) "
            "ON CONFLICT (predicate_id) DO NOTHING",
            list(PREDICATE_SPECS),
        )
        counts["ref.predicate_specs"] = len(PREDICATE_SPECS)

    if commit:
        conn.commit()
    return counts
