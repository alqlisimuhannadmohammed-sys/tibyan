import type { LabeledCode } from "../lib/api-types";
import { strings } from "../i18n/strings";

/**
 * Analysis 6 §7.7.2 / C17's `GateChecklist` ("✔ / ✘ / لا ينطبق" rows
 * sourced from a server-generated `gate_checklist[]`). B9's real API does
 * not expose that composed array yet (no `/report` endpoint, no
 * `gate_checklist` field anywhere in `schemas.py` — verified by reading
 * that file, not assumed) — building it here would mean the CLIENT
 * authoring gate rows/labels itself, which is exactly what C17 exists to
 * forbid (no duplicate authoring of judgment text on two sides).
 *
 * The honest, disclosed stand-in: render the two REAL arrays the backend
 * does return for this verdict (`unmet_conditions`, each already carrying
 * a server `label_ar`) as "what is missing" rows, with an explicit note
 * that this is not yet the full checklist. True C17 compliance needs a
 * backend-side `gate_checklist[]` composer — filed as an open question,
 * not invented here.
 */
export function GateChecklist({
  unmetConditions,
}: {
  unmetConditions: LabeledCode[];
}): JSX.Element {
  return (
    <section aria-labelledby="gate-checklist-heading">
      <h4 id="gate-checklist-heading">{strings.result.gateChecklistHeading}</h4>
      {unmetConditions.length === 0 ? (
        <p>لا شروط ناقصة مسجَّلة من الخادم لهذا الحكم.</p>
      ) : (
        <ul>
          {unmetConditions.map((c) => (
            <li key={c.code}>
              <span aria-hidden="true">✘</span> <bdi dir="auto">{c.label_ar}</bdi>{" "}
              <code>({c.code})</code>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
