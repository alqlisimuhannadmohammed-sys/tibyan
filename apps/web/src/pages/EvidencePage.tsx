import { useEffect, useMemo, useState } from "react";
import type { TibyanApiClient } from "../lib/api";
import type {
  AuditStatusResponse,
  ReportOut,
  VerdictDetailOut,
  VerdictKind,
  VerdictSummaryOut,
} from "../lib/api-types";
import { VERDICT_KIND_ORDER } from "../lib/api-types";
import { ApiProblemError } from "../lib/problem";
import type { ProblemDetail } from "../lib/problem";
import { ProblemBanner } from "../components/ProblemBanner";
import { EvidenceTable } from "../components/EvidenceTable";
import { VerdictBadge } from "../components/VerdictBadge";
import { ZeroActionEgressSection } from "../components/ZeroActionEgressSection";
import { strings } from "../i18n/strings";
import type { ObservationsOut } from "../lib/api-types";

export interface EvidencePageProps {
  client: TibyanApiClient;
  auditId: string;
}

/**
 * Task 4 — evidence-explorer screen (`#/evidence/:auditId`). Real data
 * only: a verdict-kind filter (reusing the six real closed verdict kinds
 * + `VerdictBadge`'s own color mapping, never a new color token), a
 * per-finding selector, the real witnessing-events log (`EvidenceTable`,
 * already I7-safe — no raw cookie/token value field exists anywhere in
 * `EvidenceItemOut`), the real observations list (cookies/web-storage/
 * external-party signals the backend actually records, via the same
 * `ZeroActionEgressSection` `ResultPage` already uses — not duplicated
 * logic), and the real audit-bundle hash from `GET /report`. See
 * `strings.evidence.omittedColumnsNote` for what the demo HTML's layout
 * showed that has no real backend field yet (a per-finding hash, and a
 * dedicated name+length cookie/storage table shape) — intentionally left
 * out rather than fabricated.
 */
export function EvidencePage({ client, auditId }: EvidencePageProps): JSX.Element {
  const [status, setStatus] = useState<AuditStatusResponse | null>(null);
  const [verdicts, setVerdicts] = useState<VerdictSummaryOut[]>([]);
  const [details, setDetails] = useState<Record<string, VerdictDetailOut>>({});
  const [observations, setObservations] = useState<ObservationsOut | undefined>(undefined);
  const [report, setReport] = useState<ReportOut | null>(null);
  const [problem, setProblem] = useState<ProblemDetail | null>(null);
  const [filterKind, setFilterKind] = useState<VerdictKind | "all">("all");
  const [selectedVerdictId, setSelectedVerdictId] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load(): Promise<void> {
      try {
        const [statusRes, verdictsRes] = await Promise.all([
          client.getAudit(auditId),
          client.listVerdicts(auditId),
        ]);
        if (cancelled) return;
        setStatus(statusRes);
        setVerdicts(verdictsRes.items);
        const detailEntries = await Promise.all(
          verdictsRes.items.map(async (v) => {
            const detail = await client.getVerdict(auditId, v.verdict_id);
            return [v.verdict_id, detail] as const;
          }),
        );
        if (cancelled) return;
        setDetails(Object.fromEntries(detailEntries));
        // Same discipline as ResultPage: /observations and /report are
        // never allowed to fail this whole page — each stays unrendered
        // (honest unavailable copy) on its own 404/error.
        try {
          const observationsRes = await client.getObservations(auditId);
          if (!cancelled) setObservations(observationsRes);
        } catch (observationsErr) {
          if (!(observationsErr instanceof ApiProblemError)) throw observationsErr;
        }
        try {
          const reportRes = await client.getReport(auditId);
          if (!cancelled) setReport(reportRes);
        } catch (reportErr) {
          if (!(reportErr instanceof ApiProblemError)) throw reportErr;
        }
      } catch (err) {
        if (cancelled) return;
        if (err instanceof ApiProblemError) setProblem(err.problem);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [auditId, client]);

  const filteredVerdicts = useMemo(
    () => (filterKind === "all" ? verdicts : verdicts.filter((v) => v.verdict === filterKind)),
    [verdicts, filterKind],
  );

  useEffect(() => {
    if (filteredVerdicts.length === 0) {
      setSelectedVerdictId(null);
      return;
    }
    if (!filteredVerdicts.some((v) => v.verdict_id === selectedVerdictId)) {
      const first = filteredVerdicts[0];
      if (first) setSelectedVerdictId(first.verdict_id);
    }
    // selectedVerdictId intentionally excluded: this effect only resets the
    // selection when it falls outside the current filtered set.
  }, [filteredVerdicts]);

  if (problem) {
    return <ProblemBanner problem={problem} />;
  }
  if (!status) {
    return <p>{strings.common.loading}</p>;
  }

  const selectedSummary = filteredVerdicts.find((v) => v.verdict_id === selectedVerdictId);
  const selectedDetail = selectedSummary ? details[selectedSummary.verdict_id] : undefined;

  return (
    <article aria-labelledby="evidence-page-heading">
      <h2 id="evidence-page-heading">{strings.evidence.heading}</h2>
      <p>{strings.evidence.intro}</p>

      <section>
        <label htmlFor="evidence-verdict-filter">{strings.evidence.filterLabel}</label>
        <select
          id="evidence-verdict-filter"
          value={filterKind}
          onChange={(e) => setFilterKind(e.target.value as VerdictKind | "all")}
        >
          <option value="all">{strings.evidence.filterAll}</option>
          {VERDICT_KIND_ORDER.map((kind) => {
            const example = verdicts.find((v) => v.verdict === kind);
            return (
              <option key={kind} value={kind}>
                {example?.label_ar ?? kind}
              </option>
            );
          })}
        </select>
      </section>

      {verdicts.length === 0 ? (
        <p role="status">{strings.evidence.noFindingsAtAll}</p>
      ) : filteredVerdicts.length === 0 ? (
        <p role="status">{strings.evidence.noFindingsForFilter}</p>
      ) : (
        <>
          <section>
            <label htmlFor="evidence-finding-selector">{strings.evidence.findingSelectorLabel}</label>
            <select
              id="evidence-finding-selector"
              value={selectedVerdictId ?? ""}
              onChange={(e) => setSelectedVerdictId(e.target.value)}
            >
              {filteredVerdicts.map((v) => (
                <option key={v.verdict_id} value={v.verdict_id}>
                  {v.label_ar} — {v.verdict_id}
                </option>
              ))}
            </select>
          </section>

          <section aria-labelledby="evidence-selected-heading" aria-live="polite">
            <h3 id="evidence-selected-heading">{strings.evidence.selectedFindingHeading}</h3>
            {selectedSummary ? (
              <>
                <p>
                  <VerdictBadge kind={selectedSummary.verdict} label={selectedSummary.label_ar} />
                </p>
                <section aria-labelledby={`evidence-events-${selectedSummary.verdict_id}-heading`}>
                  <h4 id={`evidence-events-${selectedSummary.verdict_id}-heading`}>
                    {strings.evidence.eventsLogHeading}
                  </h4>
                  <EvidenceTable evidence={selectedDetail?.evidence ?? []} />
                </section>
              </>
            ) : null}
          </section>
        </>
      )}

      <section aria-labelledby="evidence-observations-heading">
        <h3 id="evidence-observations-heading">{strings.evidence.technicalObservationsHeading}</h3>
        <p>{strings.evidence.technicalObservationsNote}</p>
        <ZeroActionEgressSection observations={observations} />
      </section>

      <section aria-labelledby="evidence-hash-heading">
        <h3 id="evidence-hash-heading">{strings.evidence.evidenceHashHeading}</h3>
        <p>{strings.evidence.evidenceHashNote}</p>
        {report ? (
          <p>
            <code>{report.sha256_hex}</code>
          </p>
        ) : (
          <p role="status">{strings.evidence.evidenceHashUnavailable}</p>
        )}
      </section>
    </article>
  );
}
