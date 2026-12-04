"""The Evidence Graph (EVD-02, Analysis 2's "سجل الأدلة المترابط" /
"Evidence Graph" concept — R2-SCOPE.md#B14): a pure, DB-free function that
turns an audit's already-computed facts into the exact set of
`core.graph_nodes`/`core.graph_edges` rows to upsert.

Domain purity (G6/`domain-is-pure` import-linter contract): no I/O, no
clock, no randomness, no framework import — this module only ever reads
the `*Fact` dataclasses below (plain data the caller, `tibyan.worker.
stages.run_build_graph`, already queried for real) and returns
`GraphNodeSpec`/`GraphEdgeSpec` values. It never issues SQL itself.

I17 (closed vocabularies only, never invent a code): every `kind` this
module ever returns is one of `core.graph_nodes.kind`'s own CHECK list
(`claim`, `event`, `entity`, `session`, `document`, `verdict`, `legal_ref`,
`limitation`; `artifact`/`observation` are deliberately never produced here
— see module docstring's "what this intentionally omits" below) and every
edge `type` is one of `core.graph_edges.type`'s own CHECK list
(`apps/api/migrations/sql/0002_core.sql`, both built in B2/B3, long before
this phase — this module invents neither).

I18 (observations never enter a judgment or a graph meant to explain
judgments): `core.observations` rows are never read here and never become
a node — same rule EVD-07/coverage already applies, extended to the graph.

**What this intentionally omits, and why (conservative, flagged choices —
`doc/OPEN_QUESTIONS.md`, not invented de-facto spec):**

- `INITIATED_BY` edges: `evid.events.initiator_chain` is a same-page
  script/document attribution chain (`["page", "script:gtm.js", ...]`,
  `event.schema.json`), not a cross-origin entity reference — wiring it to
  an `entity` node would misrepresent what the data actually is. Left
  unproduced until a real per-script node kind exists (not in the closed
  `core.graph_nodes.kind` vocabulary today).
- Match-derived `claim`→`entity` edges (`CONTRADICTS`/`COVERED_BY`, the two
  `core.matches.relation` values that are *also* valid `graph_edges.type`
  values) are only emitted when a `core.matches` row's `audit_entity_id` is
  actually set. Today's thin-slice `run_match` (`tibyan.worker.stages`)
  always leaves it NULL (one match row per claim, not per entity), so this
  path produces zero edges on real pipeline runs yet — real, not
  fabricated, and ready for when a future phase populates it.
  `core.matches.relation` values `EXCEEDS`/`UNRELATED`/`INDETERMINATE` have
  no corresponding `graph_edges.type` at all (the two vocabularies were
  never meant to line up completely) — never forced into a near-miss type.
- `IDENTIFIED_AS` edges (`entity`→`entity`, observed etld1-level node to a
  `ref.entities` registry row) fire only when `core.audit_entities.
  registry_entity_id` is actually set — real today for any future ENT-02/
  05/06 phase, zero edges in the current thin slice (`run_enrich_entities`
  never sets it, `doc/OPEN_QUESTIONS.md`).
- `legal_ref` nodes/`RELEVANT_TO` (verdict→legal_ref) edges: real whenever
  `core.verdict_legal_refs` has rows for this audit; today's thin-slice
  `run_gate` never writes to that table either (same disclosed gap class
  as manifests/coverage before B12b/B13) — zero such edges yet, wired for
  when it does.
- Event→verdict edges via `core.verdict_evidence.role` (`supporting` →
  `SUPPORTS`, `reproduction` → `REPRODUCED_IN`, `counter` → `CONTRADICTS`):
  same story — `core.verdict_evidence` has no writer anywhere in the
  codebase today (confirmed by a direct `grep` during this phase), so this
  mapping is wired and tested against synthetic facts but produces zero
  edges on the real lab pipeline today.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

NODE_KINDS = frozenset(
    {"claim", "event", "entity", "session", "document", "verdict", "legal_ref", "limitation"}
)
EDGE_TYPES = frozenset(
    {
        "QUOTED_FROM", "OBSERVED_IN", "SENT_TO", "INITIATED_BY", "IDENTIFIED_AS",
        "SUPPORTS", "CONTRADICTS", "COVERED_BY", "LIMITED_BY", "RELEVANT_TO", "REPRODUCED_IN",
    }
)


@dataclass(frozen=True)
class GraphNodeSpec:
    kind: str
    ref_id: str
    label: str | None = None

    def __post_init__(self) -> None:
        if self.kind not in NODE_KINDS:
            raise ValueError(f"unknown graph node kind {self.kind!r} (I17: closed vocabulary only)")


@dataclass(frozen=True)
class GraphEdgeSpec:
    src: tuple[str, str]  # (kind, ref_id)
    dst: tuple[str, str]
    type: str

    def __post_init__(self) -> None:
        if self.type not in EDGE_TYPES:
            raise ValueError(f"unknown graph edge type {self.type!r} (I17: closed vocabulary only)")


@dataclass(frozen=True)
class ClaimFact:
    claim_id: str
    document_id: str
    quote_text: str


@dataclass(frozen=True)
class VerdictFact:
    verdict_id: str
    direction: str  # forward | reverse
    claim_id: str | None
    audit_entity_id: str | None  # stringified core.audit_entities.audit_entity_id
    verdict: str  # one of the six closed verdict kinds
    limitations: tuple[str, ...]


@dataclass(frozen=True)
class EntityFact:
    audit_entity_id: str
    etld1: str
    label: str | None
    registry_entity_id: str | None = None
    registry_label: str | None = None


@dataclass(frozen=True)
class EventFact:
    event_id: str
    session_id: str
    target_etld1: str


@dataclass(frozen=True)
class VerdictEvidenceFact:
    verdict_id: str
    event_id: str
    role: str  # supporting | reproduction | counter


@dataclass(frozen=True)
class MatchFact:
    claim_id: str
    audit_entity_id: str | None
    relation: str  # CONTRADICTS | COVERED_BY | EXCEEDS | UNRELATED | INDETERMINATE


@dataclass(frozen=True)
class LegalRefFact:
    verdict_id: str
    legal_ref_id: str
    label: str | None


@dataclass(frozen=True)
class GraphFacts:
    claims: Sequence[ClaimFact]
    verdicts: Sequence[VerdictFact]
    entities: Sequence[EntityFact]
    events: Sequence[EventFact]
    verdict_evidence: Sequence[VerdictEvidenceFact] = ()
    matches: Sequence[MatchFact] = ()
    legal_refs: Sequence[LegalRefFact] = ()


_ROLE_TO_EDGE_TYPE = {
    "supporting": "SUPPORTS", "reproduction": "REPRODUCED_IN", "counter": "CONTRADICTS",
}
_REPRESENTABLE_MATCH_RELATIONS = frozenset({"CONTRADICTS", "COVERED_BY"})
_SUPPORTS_VERDICTS = frozenset({"consistent"})
_CONTRADICTS_VERDICTS = frozenset({"direct_contradiction", "potential_inconsistency"})


def build_graph(facts: GraphFacts) -> tuple[list[GraphNodeSpec], list[GraphEdgeSpec]]:
    """The one function this module exists for: facts in, the exact node/
    edge set to upsert out. Deterministic (same facts -> same nodes/edges,
    in the same order) so a caller's test can assert on it directly without
    re-deriving what the function should have produced.
    """
    nodes: dict[tuple[str, str], GraphNodeSpec] = {}
    edges: list[GraphEdgeSpec] = []

    def add_node(kind: str, ref_id: str, label: str | None = None) -> None:
        key = (kind, ref_id)
        existing = nodes.get(key)
        if existing is None or (label and not existing.label):
            nodes[key] = GraphNodeSpec(kind=kind, ref_id=ref_id, label=label)

    for c in facts.claims:
        add_node("claim", c.claim_id, c.quote_text[:120])
        add_node("document", c.document_id)
        edges.append(
            GraphEdgeSpec(("claim", c.claim_id), ("document", c.document_id), "QUOTED_FROM")
        )

    entity_by_etld1: dict[str, EntityFact] = {}
    entity_by_audit_entity_id: dict[str, EntityFact] = {}
    for e in facts.entities:
        add_node("entity", e.etld1, e.label)
        entity_by_etld1[e.etld1] = e
        entity_by_audit_entity_id[e.audit_entity_id] = e
        if e.registry_entity_id:
            add_node("entity", e.registry_entity_id, e.registry_label)
            edges.append(
                GraphEdgeSpec(
                    ("entity", e.etld1), ("entity", e.registry_entity_id), "IDENTIFIED_AS"
                )
            )

    for v in facts.verdicts:
        add_node("verdict", v.verdict_id)
        if v.direction == "forward" and v.claim_id:
            if v.verdict in _SUPPORTS_VERDICTS:
                edge_type = "SUPPORTS"
            elif v.verdict in _CONTRADICTS_VERDICTS:
                edge_type = "CONTRADICTS"
            else:
                edge_type = "RELEVANT_TO"
            edges.append(GraphEdgeSpec(("claim", v.claim_id), ("verdict", v.verdict_id), edge_type))
        elif v.direction == "reverse" and v.audit_entity_id:
            ent = entity_by_audit_entity_id.get(v.audit_entity_id)
            if ent is not None:
                edges.append(
                    GraphEdgeSpec(("entity", ent.etld1), ("verdict", v.verdict_id), "RELEVANT_TO")
                )
        for code in v.limitations:
            add_node("limitation", code)
            edges.append(
                GraphEdgeSpec(("verdict", v.verdict_id), ("limitation", code), "LIMITED_BY")
            )

    for lr in facts.legal_refs:
        add_node("legal_ref", lr.legal_ref_id, lr.label)
        edges.append(
            GraphEdgeSpec(("verdict", lr.verdict_id), ("legal_ref", lr.legal_ref_id), "RELEVANT_TO")
        )

    for ev in facts.events:
        add_node("event", ev.event_id)
        add_node("session", ev.session_id)
        edges.append(
            GraphEdgeSpec(("event", ev.event_id), ("session", ev.session_id), "OBSERVED_IN")
        )
        target_ent = entity_by_etld1.get(ev.target_etld1)
        if target_ent is not None:
            edges.append(
                GraphEdgeSpec(("event", ev.event_id), ("entity", target_ent.etld1), "SENT_TO")
            )

    for vefact in facts.verdict_evidence:
        role_edge_type = _ROLE_TO_EDGE_TYPE.get(vefact.role)
        if role_edge_type is not None:
            edges.append(
                GraphEdgeSpec(
                    ("event", vefact.event_id), ("verdict", vefact.verdict_id), role_edge_type
                )
            )

    for m in facts.matches:
        if m.relation not in _REPRESENTABLE_MATCH_RELATIONS or m.audit_entity_id is None:
            continue
        ent = entity_by_audit_entity_id.get(m.audit_entity_id)
        if ent is not None:
            edges.append(GraphEdgeSpec(("claim", m.claim_id), ("entity", ent.etld1), m.relation))

    seen: set[tuple[tuple[str, str], tuple[str, str], str]] = set()
    unique_edges: list[GraphEdgeSpec] = []
    for edge in edges:
        key = (edge.src, edge.dst, edge.type)
        if key in seen:
            continue
        seen.add(key)
        unique_edges.append(edge)

    return list(nodes.values()), unique_edges


__all__ = [
    "EDGE_TYPES",
    "NODE_KINDS",
    "ClaimFact",
    "EntityFact",
    "EventFact",
    "GraphEdgeSpec",
    "GraphFacts",
    "GraphNodeSpec",
    "LegalRefFact",
    "MatchFact",
    "VerdictEvidenceFact",
    "VerdictFact",
    "build_graph",
]
