import type { EvidenceItemOut } from "../lib/api-types";
import { strings } from "../i18n/strings";

/** Analysis 6 §7.7.3's witnessing-events table: state, session, entity +
 * confidence, evidence level, role. Raw values never existed in the first
 * place (I7) — only name/fingerprint/length ever reach this layer, and
 * this component does not even receive those fields (the real
 * `EvidenceItemOut` the backend sends has no raw-value field to render by
 * mistake). */
export function EvidenceTable({ evidence }: { evidence: EvidenceItemOut[] }): JSX.Element {
  if (evidence.length === 0) {
    return <p>{strings.result.evidenceEmpty}</p>;
  }
  return (
    <table>
      <caption className="visually-hidden">{strings.result.evidenceHeading}</caption>
      <thead>
        <tr>
          <th scope="col">حالة الموافقة</th>
          <th scope="col">الجلسة</th>
          <th scope="col">الجهة</th>
          <th scope="col">الثقة</th>
          <th scope="col">مستوى الدليل</th>
          <th scope="col">الدور</th>
        </tr>
      </thead>
      <tbody>
        {evidence.map((item) => (
          <tr key={item.event_id}>
            <td>{item.consent_state ?? "—"}</td>
            <td>{item.session_flow ?? "—"}</td>
            <td>
              <bdi dir="auto">{item.entity.name ?? "جهة غير معروفة"}</bdi>
            </td>
            <td>{item.entity.confidence ?? "—"}</td>
            <td>{item.evidence_level ?? "—"}</td>
            <td>{item.role}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
