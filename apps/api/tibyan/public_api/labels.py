"""`label_ar`/`label_en` lookups the REST surface attaches to codes it
returns (Analysis 3 §4.7.1: "العناوين العربية الثابتة... تأتي من الخادم
كأكواد مع label_ar، فلا تتكرر في العملاء"). Reads the SAME
`packages/schemas/src/schema/taxonomy/*.schema.json` files B3's seeder
already treats as the single source of truth (`tibyan.adapters.db.
taxonomy_seed`) — this module adds zero new label text anywhere; it only
indexes what those files already carry under `x_taxonomy.terms` (I17 DRY).

Two kinds of labels:
- Taxonomy kinds that ARE rows in `ref.taxonomy_terms` (e.g. `limitation`,
  `unmet_condition`, `ambiguity_basis`) — these could also be read with a
  SQL JOIN; this module reads the JSON directly instead so label lookup
  never needs its own database round trip on the request path.
- `verdict_kind`/`verdict_ceiling` — `x_taxonomy.kind` is `null` for both
  (they are native PostgreSQL ENUMs, not `ref.taxonomy_terms` rows: see
  `verdict-kind.schema.json`'s own `backing` field), but the same JSON file
  still carries their `label_ar`/`label_en` terms, which is what every
  verdict/ceiling-labeling call below actually reads.
"""

from __future__ import annotations

from functools import lru_cache

from tibyan.adapters.db.taxonomy_seed import TaxonomyFile, find_taxonomy_dir, load_taxonomy_files


@lru_cache(maxsize=1)
def _files_by_title() -> dict[str, TaxonomyFile]:
    return {f.title: f for f in load_taxonomy_files(find_taxonomy_dir())}


@lru_cache(maxsize=1)
def _terms_by_kind() -> dict[str, dict[str, dict[str, str]]]:
    """`{kind: {code: {"label_ar": ..., "label_en": ...}}}` for every
    taxonomy file whose `x_taxonomy.kind` is non-null.
    """
    out: dict[str, dict[str, dict[str, str]]] = {}
    for f in _files_by_title().values():
        if f.kind is None:
            continue
        out.setdefault(f.kind, {})
        for term in f.terms:
            out[f.kind][term["code"]] = {"label_ar": term["label_ar"], "label_en": term["label_en"]}
    return out


def label_for(kind: str, code: str) -> dict[str, str] | None:
    """`label_ar`/`label_en` for a `ref.taxonomy_terms`-backed code
    (`kind` in {'limitation', 'unmet_condition', 'ambiguity_basis', ...}).
    `None` if the code is not in the taxonomy a client should treat as a
    disclosed "unknown code" case (Analysis 6 §7.8.1's own named state),
    never a silently invented label.
    """
    return _terms_by_kind().get(kind, {}).get(code)


@lru_cache(maxsize=1)
def _enum_labels(title: str) -> dict[str, dict[str, str]]:
    f = _files_by_title()[title]
    return {t["code"]: {"label_ar": t["label_ar"], "label_en": t["label_en"]} for t in f.terms}


def verdict_kind_label(code: str) -> dict[str, str] | None:
    return _enum_labels("VerdictKind").get(code)


def verdict_ceiling_label(code: str) -> dict[str, str] | None:
    return _enum_labels("VerdictCeiling").get(code)


def entity_category_label(code: str) -> dict[str, str] | None:
    """Follow-up (MY-AUDITS final-polish, Part C item 1): `EntityCategory`'s
    own `x_taxonomy.kind` is `null` (same family as `VerdictKind`/
    `VerdictCeiling` above — a closed enum carried in this taxonomy file
    for its label text, not a `ref.taxonomy_terms` row), so this reads it
    the same way those two already do, not via `label_for`."""
    return _enum_labels("EntityCategory").get(code)


def labels_for_codes(kind: str, codes: list[str]) -> list[dict[str, str]]:
    """Each code paired with its label, in the order given — the shape every
    `limitations`/`unmet_conditions`/`ambiguity_basis` array in a response
    uses (`{"code": ..., "label_ar": ..., "label_en": ...}`).
    """
    out: list[dict[str, str]] = []
    for code in codes:
        label = label_for(kind, code) or {"label_ar": code, "label_en": code}
        out.append({"code": code, **label})
    return out


__all__ = [
    "entity_category_label",
    "label_for",
    "labels_for_codes",
    "verdict_ceiling_label",
    "verdict_kind_label",
]
