"""`GET /audits/{id}/graph` (EVD-02, R2-SCOPE.md#B14) + the audit bundle's
`graph.json` (EVD-05/06) share this exact same read — one query, two
callers (`routes_audits.py`/`bundle.py`), DRY per CLAUDE.md. Serves the
real `core.graph_nodes`/`core.graph_edges` rows `tibyan.worker.stages.
run_build_graph` writes (`tibyan.domain.graph.build_graph`, B14) — this
module performs no graph construction of its own, only a read.
"""

from __future__ import annotations

import psycopg

from tibyan.public_api.errors import NotFoundError
from tibyan.public_api.schemas import GraphEdgeOut, GraphNodeOut, GraphOut


def fetch_graph(conn: psycopg.Connection, audit_id: str) -> GraphOut:
    """`NotFoundError` (404) if `build_graph` has not run yet for this
    audit — an empty `nodes: []`/`edges: []` is never returned in place of
    a real 404, matching `get_coverage`'s own rule (B13) exactly: a real
    audit with genuinely zero claims/verdicts/events still produces at
    least nothing in `core.graph_nodes`, so "no rows yet" and "stage never
    ran" would otherwise be indistinguishable — querying `core.
    audit_stages` directly removes that ambiguity.
    """
    stage_row = conn.execute(
        "SELECT status FROM core.audit_stages WHERE audit_id = %s AND stage = 'build_graph'",
        (audit_id,),
    ).fetchone()
    if stage_row is None or stage_row[0] != "succeeded":
        raise NotFoundError()

    node_rows = conn.execute(
        "SELECT node_id, kind, ref_id, label FROM core.graph_nodes "
        "WHERE audit_id = %s ORDER BY kind, ref_id",
        (audit_id,),
    ).fetchall()
    nodes = [
        GraphNodeOut(node_id=str(node_id), kind=kind, ref_id=ref_id, label=label)
        for node_id, kind, ref_id, label in node_rows
    ]

    edge_rows = conn.execute(
        "SELECT src, dst, type FROM core.graph_edges "
        "WHERE audit_id = %s ORDER BY type, src, dst",
        (audit_id,),
    ).fetchall()
    edges = [
        GraphEdgeOut(src=str(src), dst=str(dst), type=edge_type)
        for src, dst, edge_type in edge_rows
    ]

    return GraphOut(audit_id=audit_id, nodes=nodes, edges=edges)


__all__ = ["fetch_graph"]
