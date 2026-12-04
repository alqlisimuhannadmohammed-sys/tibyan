/**
 * The Evidence Graph (EVD-02, R2-SCOPE.md#B14) — a real, interactive
 * rendering of `GET /audits/{id}/graph`'s real `core.graph_nodes`/
 * `core.graph_edges` rows (`tibyan.domain.graph.build_graph`, B14). No
 * graph-layout dependency is added (`doc/DECISIONS.md#D-ENG-B14-1`): nodes
 * are grouped into fixed columns by `kind` (the same closed vocabulary the
 * backend already enforces) and stacked vertically within each column — a
 * deterministic, dependency-free layout that stays legible for the real
 * audit sizes this project's own lab scenarios produce (a handful to a
 * few dozen nodes), same minimal-dependency bias as `router.tsx`'s
 * hand-rolled hash router or `lib/sse.ts`'s plain `EventSource` wrapper.
 *
 * "Interactive" (the task's own word): clicking a node highlights it and
 * every edge/node directly connected to it (plain React state, no
 * library); every node/edge also carries an SVG `<title>` tooltip, and a
 * `<details>` text fallback below lists every node/edge for anyone who
 * cannot or does not want to read the SVG (also what lets a screen reader
 * — or this phase's own banned-phrase text scan — see the real content).
 *
 * I6: nothing here ever renders a score/weight/strength — node size and
 * position are fixed by column/index only, never by any numeric field
 * the backend does not even send (`GraphNodeOut`/`GraphEdgeOut` have no
 * such field at all, `lib/api-types.ts`).
 */
import { useMemo, useState } from "react";
import type { GraphEdgeOut, GraphNodeOut, GraphOut } from "../lib/api-types";
import { strings } from "../i18n/strings";

const KIND_ORDER: GraphNodeOut["kind"][] = [
  "document",
  "claim",
  "event",
  "session",
  "entity",
  "verdict",
  "legal_ref",
  "limitation",
  "artifact",
  "observation",
];

const KIND_LABEL_AR: Record<GraphNodeOut["kind"], string> = {
  document: "وثيقة",
  claim: "ادعاء",
  event: "حدث",
  session: "جلسة",
  entity: "جهة",
  verdict: "حكم",
  legal_ref: "مرجع تنظيمي",
  limitation: "حدّ استنتاج",
  artifact: "أثر",
  observation: "ملاحظة",
};

const COLUMN_WIDTH = 160;
const ROW_HEIGHT = 56;
const NODE_RADIUS = 8;
const MARGIN = 24;

interface LaidOutNode extends GraphNodeOut {
  x: number;
  y: number;
}

function layoutNodes(nodes: GraphNodeOut[]): LaidOutNode[] {
  const byKind = new Map<string, GraphNodeOut[]>();
  for (const n of nodes) {
    const list = byKind.get(n.kind) ?? [];
    list.push(n);
    byKind.set(n.kind, list);
  }
  const laidOut: LaidOutNode[] = [];
  let colIndex = 0;
  for (const kind of KIND_ORDER) {
    const inKind = byKind.get(kind);
    if (!inKind || inKind.length === 0) continue;
    inKind.forEach((n, rowIndex) => {
      laidOut.push({
        ...n,
        x: MARGIN + colIndex * COLUMN_WIDTH,
        y: MARGIN + rowIndex * ROW_HEIGHT,
      });
    });
    colIndex += 1;
  }
  return laidOut;
}

export function EvidenceGraph({ graph }: { graph: GraphOut }): JSX.Element {
  const [selected, setSelected] = useState<string | null>(null);
  const laidOut = useMemo(() => layoutNodes(graph.nodes), [graph.nodes]);
  const byId = useMemo(() => new Map(laidOut.map((n) => [n.node_id, n])), [laidOut]);

  const connected = useMemo(() => {
    if (!selected) return null;
    const ids = new Set<string>([selected]);
    for (const e of graph.edges) {
      if (e.src === selected) ids.add(e.dst);
      if (e.dst === selected) ids.add(e.src);
    }
    return ids;
  }, [selected, graph.edges]);

  if (graph.nodes.length === 0) {
    return (
      <section aria-labelledby="graph-heading">
        <h3 id="graph-heading">{strings.result.graphHeading}</h3>
        <p>{strings.result.graphEmpty}</p>
      </section>
    );
  }

  const maxCols = new Set(laidOut.map((n) => n.kind)).size;
  const maxRows = Math.max(
    1,
    ...KIND_ORDER.map((k) => graph.nodes.filter((n) => n.kind === k).length),
  );
  const width = MARGIN * 2 + Math.max(1, maxCols) * COLUMN_WIDTH;
  const height = MARGIN * 2 + maxRows * ROW_HEIGHT;

  return (
    <section aria-labelledby="graph-heading">
      <h3 id="graph-heading">{strings.result.graphHeading}</h3>
      <p>{strings.result.graphLegend}</p>
      <svg
        role="img"
        aria-label={strings.result.graphHeading}
        viewBox={`0 0 ${String(width)} ${String(height)}`}
        width="100%"
        style={{ maxWidth: `${String(width)}px`, height: "auto" }}
      >
        {graph.edges.map((e: GraphEdgeOut, i: number) => {
          const src = byId.get(e.src);
          const dst = byId.get(e.dst);
          if (!src || !dst) return null;
          const dimmed = connected !== null && !(connected.has(e.src) && connected.has(e.dst));
          return (
            <line
              key={`edge-${String(i)}`}
              x1={src.x}
              y1={src.y}
              x2={dst.x}
              y2={dst.y}
              stroke="currentColor"
              strokeOpacity={dimmed ? 0.15 : 0.6}
              strokeWidth={1}
            >
              <title>{e.type}</title>
            </line>
          );
        })}
        {laidOut.map((n) => {
          const dimmed = connected !== null && !connected.has(n.node_id);
          return (
            <g
              key={n.node_id}
              transform={`translate(${String(n.x)}, ${String(n.y)})`}
              onClick={() => {
                setSelected((cur) => (cur === n.node_id ? null : n.node_id));
              }}
              style={{ cursor: "pointer", opacity: dimmed ? 0.35 : 1 }}
              role="button"
              tabIndex={0}
              aria-pressed={selected === n.node_id}
              onKeyDown={(evt) => {
                if (evt.key === "Enter" || evt.key === " ") {
                  setSelected((cur) => (cur === n.node_id ? null : n.node_id));
                }
              }}
            >
              <title>
                {KIND_LABEL_AR[n.kind]}: {n.label ?? n.ref_id}
              </title>
              <circle r={NODE_RADIUS} fill="currentColor" />
              {/* SVG text has no `dir` attribute in React's typings — the
                  bidi-isolated, screen-reader-visible text for this same
                  label lives in the `<details>` text fallback below
                  (`<bdi dir="auto">`), matching every other real-backend
                  verdict text's own "at least one `<bdi dir=auto>`" rule. */}
              <text x={NODE_RADIUS + 4} y={4} fontSize={11} fill="currentColor">
                {(n.label ?? n.ref_id).slice(0, 24)}
              </text>
            </g>
          );
        })}
      </svg>
      <details>
        <summary>قائمة نصية كاملة (عُقد وحواف)</summary>
        <ul>
          {graph.nodes.map((n) => (
            <li key={n.node_id}>
              {KIND_LABEL_AR[n.kind]} — <bdi dir="auto">{n.label ?? n.ref_id}</bdi>
            </li>
          ))}
        </ul>
        <ul>
          {graph.edges.map((e, i) => (
            <li key={i}>
              {e.src} → {e.dst} ({e.type})
            </li>
          ))}
        </ul>
      </details>
    </section>
  );
}
