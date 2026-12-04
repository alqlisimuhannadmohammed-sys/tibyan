import type { ObservationOut, ObservationsOut } from "../lib/api-types";
import { strings } from "../i18n/strings";

/**
 * D9 (Analysis 3, line 8)/AC-7.5: the Zero-Action Egress record is "the
 * first section after the summary" in the approved report layout
 * (`doc/PLAN.md#B10`). Stage 1 quick-fix #7 built the real `GET
 * /audits/{id}/observations` read endpoint (`core.observations`, B2/B3
 * schema, zero writer anywhere in the codebase as of this phase —
 * `doc/OPEN_QUESTIONS.md#43`) — this component now renders real rows when
 * `observations` is passed, and falls back to the original "not measured
 * yet" disclosure (never a bare empty state that could read as "clean/
 * safe", AC-7.5's own rule) only when the caller has no data at all yet
 * (e.g. the fetch has not resolved, or `ResultPage` could not reach the
 * endpoint).
 *
 * A real, honest EMPTY `rows: []` (the table has no real writer yet, so
 * every audit gets this today) is rendered as its own explicit sentence —
 * `strings.result.observationsEmpty` — which is deliberately distinct
 * wording from "not measured yet": one says "we looked and found nothing
 * recorded", the other says "there is no read point at all". Conflating
 * the two would misrepresent which gap is real.
 *
 * I17/I18: `type` is shown via a hand-written label map sourced directly
 * from `packages/schemas/src/schema/taxonomy/observation-types.schema.json`
 * (the closed `ObservationType` vocabulary) — never invented, and an
 * unrecognized future code falls back to the raw string rather than
 * crashing. I6: no score/severity treatment of any observation — plain
 * type label + payload fields + limitations, nothing ranked or coloured.
 */
const OBSERVATION_TYPE_LABEL_AR: Record<string, string> = {
  ZERO_ACTION_EGRESS: "سجل الخروج الصامت",
  GEO_INDICATOR: "مؤشر الموقع للجهات المستقبِلة",
  CONSENT_UI_PATTERN: "تناظر الأزرار وعدد النقرات والافتراضيات",
  DECLARED_NOT_OBSERVED: "الإفصاح العكسي",
  LANG_DIFF: "فروق النسختين",
  FP_SIGNAL: "إشارات البصمة",
  INTERNAL_CONTRADICTION: "تناقض داخلي (يمكن ربطه بحكم)",
  FIX_HINT: "ملاحظة إصلاح للمطور",
};

function typeLabel(type: string): string {
  return OBSERVATION_TYPE_LABEL_AR[type] ?? type;
}

/**
 * POLISH-3 item 2: `observation.payload` is a free-form, per-`type` bag
 * (I17/I18 — observations are closed-vocabulary at the `type` level only,
 * never at the payload-field level), so a literal `key: JSON.stringify(value)`
 * dump was leaking raw internal field names (`claim_id`, `detail`,
 * `statement_ar`, `declared_quote`, `scope_pages_limited`, …) straight onto
 * the user-facing report. Known fields get a plain Arabic label and a
 * plainly-formatted value; purely internal identifiers that mean nothing to
 * a reader (ids used only to cross-link rows server-side) are dropped
 * rather than shown garbled. An unrecognized future field still falls back
 * to its raw key — honest, never invented — but only once it has at least
 * one recognized field alongside it has this row proven worth rendering at
 * all (a row with only unrecognized/dropped fields renders no payload list,
 * same as one with an empty payload).
 */
const PAYLOAD_KEY_LABEL_AR: Record<string, string> = {
  detail: "التفاصيل",
  statement_ar: "النص",
  declared_quote: "الاقتباس المعلن في السياسة",
  domain: "النطاق",
  recipient: "الجهة المستقبِلة",
  language: "اللغة",
};
const PAYLOAD_KEY_DROP = new Set(["claim_id", "scope_pages_limited", "observation_id"]);

function formatPayloadValue(value: unknown): string {
  if (typeof value === "boolean") return value ? "نعم" : "لا";
  if (Array.isArray(value)) return value.map((v) => String(v)).join("، ");
  if (value === null || value === undefined) return "—";
  // POLISH-3 item C: a plain object payload value (`{...}`, not a
  // primitive) used to stringify to the literal, meaningless
  // "[object Object]" — real defect found live on a fresh google.com
  // audit's "الإفصاح العكسي" row. JSON.stringify at least shows the real
  // structure rather than a useless placeholder; still not a full fix for
  // every possible shape (payload is genuinely free-form per `type`).
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function ObservationRow({ observation }: { observation: ObservationOut }): JSX.Element {
  const payloadEntries = Object.entries(observation.payload).filter(
    ([key]) => !PAYLOAD_KEY_DROP.has(key),
  );
  return (
    <li>
      <strong>{typeLabel(observation.type)}</strong>
      {payloadEntries.length > 0 ? (
        <ul>
          {payloadEntries.map(([key, value]) => (
            <li key={key}>
              {PAYLOAD_KEY_LABEL_AR[key] ?? key}: {formatPayloadValue(value)}
            </li>
          ))}
        </ul>
      ) : null}
      {observation.limitations.length > 0 ? (
        <p>
          {strings.result.observationsLimitationsLabel}: {observation.limitations.join("، ")}
        </p>
      ) : null}
    </li>
  );
}

export function ZeroActionEgressSection({
  observations,
}: {
  observations?: ObservationsOut | undefined;
}): JSX.Element {
  if (!observations) {
    return <></>;
  }

  return (
    <section aria-labelledby="zero-action-egress-heading">
      <h3 id="zero-action-egress-heading">{strings.result.zeroActionEgressHeading}</h3>
      <p>{strings.result.observationsDisclaimer}</p>
      {observations.rows.length === 0 ? (
        <p role="status">{strings.result.observationsEmpty}</p>
      ) : (
        <ul>
          {observations.rows.map((observation) => (
            <ObservationRow key={observation.observation_id} observation={observation} />
          ))}
        </ul>
      )}
    </section>
  );
}
