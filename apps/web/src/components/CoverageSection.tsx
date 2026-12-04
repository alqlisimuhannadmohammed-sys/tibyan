import type { CoverageOut, CoverageRowOut } from "../lib/api-types";
import { strings } from "../i18n/strings";

/**
 * Evidence Coverage (EVD-07, Analysis 5 §6.12 / Analysis 6 §7.7.8 — B13
 * built the real `GET /audits/{id}/coverage` endpoint and `lib/api.ts`'s
 * `getCoverage` client call, but left no UI consumer
 * (`doc/phases/B13-report.md`: "بلا عرض واجهة بعد"). This component is
 * that real display, finishing WEB-03's report-structure item 7 — plain
 * "num/den" fraction text per row, never a percentage/bar/gauge, and never
 * a single summed total across metrics (I6/W3: "عدّادات... بلا مجموع ولا
 * نسبة ولا درجة، ولا ترتيب يوحي بدرجة"). `den=0` renders the literal
 * "لا ينطبق" (Analysis 5 §6.12's own rule), never "0/0" or a blank cell.
 */
const METRIC_LABEL_AR: Record<CoverageRowOut["metric"], string> = {
  claim: strings.result.coverageMetricClaim,
  event: strings.result.coverageMetricEvent,
  identity: strings.result.coverageMetricIdentity,
};

const SCOPE_LABEL_AR: Record<CoverageRowOut["scope"], string> = {
  all: strings.result.coverageScopeAll,
  zero_action: strings.result.coverageScopeZeroAction,
};

function fractionText(row: CoverageRowOut): string {
  if (row.den === 0) return strings.result.coverageNotApplicable;
  return `${String(row.num)}/${String(row.den)}`;
}

export function CoverageSection({ coverage }: { coverage: CoverageOut }): JSX.Element {
  if (coverage.rows.length === 0) {
    return (
      <section aria-labelledby="coverage-heading">
        <h3 id="coverage-heading">{strings.result.coverageHeading}</h3>
        <p>{strings.result.coverageEmpty}</p>
      </section>
    );
  }

  return (
    <section aria-labelledby="coverage-heading">
      <h3 id="coverage-heading">{strings.result.coverageHeading}</h3>
      {/* Analysis 6 §7.7.8's own fixed sentence — always shown, never
          conditional on the fraction's value (I6: no "good/bad" threshold). */}
      <p>{strings.result.coverageDisclaimer}</p>
      <ul>
        {coverage.rows.map((row, i) => (
          <li key={`${row.metric}-${row.scope}-${row.verif_class ?? "none"}-${String(i)}`}>
            <strong>{METRIC_LABEL_AR[row.metric]}</strong> — {SCOPE_LABEL_AR[row.scope]}
            {row.verif_class ? ` (${row.verif_class})` : ""}
            {": "}
            <bdi dir="ltr">{fractionText(row)}</bdi>
          </li>
        ))}
      </ul>
    </section>
  );
}
