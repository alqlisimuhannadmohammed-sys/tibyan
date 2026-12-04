import type { VerdictKind } from "./api-types";

export type OutcomeState = "risks_observed" | "no_risks_observed" | "insufficient_evidence";

/** Mirrors `apps/api/tibyan/public_api/report_view.py::compute_outcome_state`
 * exactly (same three-state rule, same risk-trigger kinds) so a list card's
 * outcome chip never drifts from what the real report page/PDF say for the
 * same audit — this reads `AuditStatusResponse.verdict_counts`, which is
 * already returned by `GET /audits/{id}` (no extra request, no new backend
 * field). */
const RISK_TRIGGER_KINDS: ReadonlySet<VerdictKind> = new Set([
  "direct_contradiction",
  "potential_inconsistency",
  "missing_disclosure",
]);

export function computeOutcomeState(
  verdictCounts: Partial<Record<VerdictKind, number>>,
): OutcomeState {
  const hasRisk = Object.entries(verdictCounts).some(
    ([kind, count]) => RISK_TRIGGER_KINDS.has(kind as VerdictKind) && (count ?? 0) > 0,
  );
  if (hasRisk) return "risks_observed";
  const total = Object.values(verdictCounts).reduce((sum, n) => sum + (n ?? 0), 0);
  const insufficient = verdictCounts.insufficient_evidence ?? 0;
  if (total === 0 || insufficient * 2 > total) return "insufficient_evidence";
  return "no_risks_observed";
}
