import type { LabeledCode } from "../lib/api-types";
import { strings } from "../i18n/strings";

/**
 * POL-08/POL-09 (B17): `core.verdicts.ambiguity_basis` (non-empty exactly
 * when `verdict === "ambiguous_disclosure"`, enforced by a real DB CHECK
 * constraint since B4/B9) was never returned by `GET /audits/{id}/verdicts/
 * {id}` before this phase — an `ambiguous_disclosure` verdict gave no real
 * reason at all. Mirrors `LimitationList.tsx`'s own pattern: labeled codes
 * only (I6 — no score/weight anywhere), an explicit empty-state sentence
 * rather than silently rendering nothing.
 */
export function AmbiguityBasisList({ basis }: { basis: LabeledCode[] }): JSX.Element | null {
  if (basis.length === 0) {
    return null;
  }
  return (
    <section aria-labelledby="ambiguity-basis-heading">
      <h4 id="ambiguity-basis-heading">{strings.result.ambiguityBasisHeading}</h4>
      <ul>
        {basis.map((b) => (
          <li key={b.code} className="ambiguity-basis-badge">
            <bdi dir="auto">{b.label_ar}</bdi> <code>({b.code})</code>
          </li>
        ))}
      </ul>
    </section>
  );
}
