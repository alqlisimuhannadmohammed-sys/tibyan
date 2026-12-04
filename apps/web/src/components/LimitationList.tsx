import type { LabeledCode } from "../lib/api-types";
import { strings } from "../i18n/strings";

/** I5: limitations are shown for EVERY verdict, unconditionally — this
 * component never returns `null` on an empty list; it says so explicitly
 * instead (there is no "clean" empty state here, matching AC-7.7's rule
 * for evidence coverage: an empty set is never silently read as good
 * news). */
export function LimitationList({ limitations }: { limitations: LabeledCode[] }): JSX.Element {
  return (
    <section aria-labelledby="limitations-heading">
      <h4 id="limitations-heading">{strings.result.limitationsHeading}</h4>
      <p>{strings.result.limitationsAlwaysShown}</p>
      {limitations.length === 0 ? (
        <p>لم يسجّل الخادم أي حدّ استنتاج إضافي لهذا الحكم تحديداً.</p>
      ) : (
        <ul>
          {limitations.map((l) => (
            <li key={l.code} className="limitation-badge">
              <bdi dir="auto">{l.label_ar}</bdi> <code>({l.code})</code>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
