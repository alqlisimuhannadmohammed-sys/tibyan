import type { VerdictKind } from "@tibyan/schemas";
import { presentVerdict } from "../lib/verdictPresentation";

/**
 * Renders exactly one of the six closed verdict kinds as a categorical
 * badge. `label` MUST come from the server (`label_ar`/`label_en` —
 * Analysis 6 §7.6/C17's `sentence_ar` principle: the UI never authors a
 * verdict sentence itself). There is deliberately no numeric prop here at
 * all — not even an optional one — so a future caller cannot bolt a
 * percentage onto this component without changing its type (I6 applied to
 * the type system, not just a runtime check).
 */
export function VerdictBadge({ kind, label }: { kind: VerdictKind; label: string }): JSX.Element {
  const presentation = presentVerdict(kind);
  return (
    <span className={presentation.badgeClassName}>
      <bdi dir="auto">{label}</bdi>
    </span>
  );
}
