/**
 * The Consent-State Matrix (CON-04/CON-06, R2-SCOPE.md#B22) — a real
 * rendering of `GET /audits/{id}/consent-matrix`'s real `core.
 * consent_matrix_cells`/`core.consent_persistence_checks` rows
 * (`tibyan.domain.consent_matrix`, B22). Cell wording is copied literally
 * from Analysis/Detailed Analysis 6.txt §7.7.7's own table (رُصد/لم
 * يُرصد/لم تُختبر/جلسة غير صالحة/لا يدحض ولا يثبت) — the `not_observed`/
 * `not_tested` distinction is the whole point of epistemic restraint (G1)
 * and is never collapsed here.
 *
 * I6: no score/percentage/colour-coded strength anywhere — every cell is a
 * fixed closed-vocabulary label plus a plain "k/n" session count, never a
 * single numeric cell value standing alone.
 */
import type { ConsentMatrixCellOut, ConsentMatrixOut } from "../lib/api-types";
import { strings } from "../i18n/strings";

const STATE_ORDER: ConsentMatrixCellOut["consent_state"][] = [
  "before",
  "after_reject",
  "reload_after_reject",
  "after_accept",
];

const STATE_LABEL_AR: Record<ConsentMatrixCellOut["consent_state"], string> = {
  before: strings.result.consentStateBefore,
  after_reject: strings.result.consentStateAfterReject,
  reload_after_reject: strings.result.consentStateReloadAfterReject,
  after_accept: strings.result.consentStateAfterAccept,
};

const CELL_LABEL_AR: Record<ConsentMatrixCellOut["cell_state"], string> = {
  observed: strings.result.cellObserved,
  not_observed: strings.result.cellNotObserved,
  not_tested: strings.result.cellNotTested,
  invalid_session: strings.result.cellInvalidSession,
  out_of_claim_scope: strings.result.cellOutOfClaimScope,
};

const PERSISTENCE_LABEL_AR: Record<string, string> = {
  honored: strings.result.persistenceHonored,
  recurred: strings.result.persistenceRecurred,
  cannot_determine: strings.result.persistenceCannotDetermine,
};

function cellText(cell: ConsentMatrixCellOut | undefined): string {
  if (!cell) return CELL_LABEL_AR.not_tested;
  switch (cell.cell_state) {
    case "observed":
      return `${CELL_LABEL_AR.observed} (${String(cell.observed_sessions)}/${String(cell.valid_sessions)})`;
    case "not_observed":
      return `${CELL_LABEL_AR.not_observed} (${String(cell.valid_sessions)} جلسات)`;
    case "invalid_session":
      return `${CELL_LABEL_AR.invalid_session}${
        cell.invalid_reasons.length > 0 ? `: ${cell.invalid_reasons.join(", ")}` : ""
      }`;
    default:
      return CELL_LABEL_AR[cell.cell_state];
  }
}

export function ConsentMatrixTable({ matrix }: { matrix: ConsentMatrixOut }): JSX.Element {
  if (matrix.rows.length === 0) {
    return (
      <section aria-labelledby="consent-matrix-heading">
        <h3 id="consent-matrix-heading">{strings.result.consentMatrixHeading}</h3>
        <p>{strings.result.consentMatrixEmpty}</p>
      </section>
    );
  }

  const persistenceByRow = new Map(matrix.persistence_checks.map((p) => [p.row_key, p]));

  return (
    <section aria-labelledby="consent-matrix-heading">
      <h3 id="consent-matrix-heading">{strings.result.consentMatrixHeading}</h3>
      <p>{strings.result.consentMatrixLegend}</p>
      <table>
        <thead>
          <tr>
            <th scope="col">الظاهرة</th>
            {STATE_ORDER.map((s) => (
              <th scope="col" key={s}>
                {STATE_LABEL_AR[s]}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {matrix.rows.map((row) => {
            const cellsByState = new Map(row.cells.map((c) => [c.consent_state, c]));
            return (
              <tr key={row.row_key}>
                <th scope="row">
                  <bdi dir="auto">{row.row_key}</bdi>
                </th>
                {STATE_ORDER.map((s) => (
                  <td key={s}>{cellText(cellsByState.get(s))}</td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>

      <h4 id="consent-persistence-heading">{strings.result.consentPersistenceHeading}</h4>
      <ul aria-labelledby="consent-persistence-heading">
        {matrix.rows.map((row) => {
          const check = persistenceByRow.get(row.row_key);
          if (!check) return null;
          return (
            <li key={row.row_key}>
              <bdi dir="auto">{row.row_key}</bdi>:{" "}
              {PERSISTENCE_LABEL_AR[check.outcome] ?? check.outcome}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
