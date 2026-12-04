import { useEffect, useState } from "react";
import type { TibyanApiClient } from "../lib/api";
import type {
  AuditStatusResponse,
  ConsentMatrixOut,
  CoverageOut,
  GraphOut,
  ObservationsOut,
  ReportOut,
  ReportViewOut,
} from "../lib/api-types";
import { ApiProblemError } from "../lib/problem";
import type { ProblemDetail } from "../lib/problem";
import { ProblemBanner } from "../components/ProblemBanner";
import { ZeroActionEgressSection } from "../components/ZeroActionEgressSection";
import { EvidenceGraph } from "../components/EvidenceGraph";
import { ConsentMatrixTable } from "../components/ConsentMatrixTable";
import { CoverageSection } from "../components/CoverageSection";
import { DownloadBundleButton } from "../components/DownloadBundleButton";
import { DownloadReportPdfButton } from "../components/DownloadReportPdfButton";
import { ManifestModal } from "../components/ManifestModal";
import { strings } from "../i18n/strings";

export interface ResultPageProps {
  client: TibyanApiClient;
  auditId: string;
  /** UI-THEME item 3: a real audit that is still `queued`/`running` has no
   * finished report to show at all -- opening its result URL redirects to
   * its real progress screen instead of sitting on an empty "جارٍ
   * التحميل…" forever. */
  onRedirectToStatus?: (auditId: string) => void;
}

const GLOSS_LABEL_AR = "ترجمة تقريبية للتوضيح (ليست جزءًا من الدليل)";

function QuoteBlock({ quote }: { quote: ReportViewOut["findings"][number]["quote"] }): JSX.Element | null {
  if (!quote) return null;
  const shown = quote.text_context ?? quote.text_original;
  return (
    <div>
      <p lang="en" dir="ltr">
        <bdi>“{shown}”</bdi>
      </p>
      {quote.gloss_ar ? (
        <p>
          <em>
            {GLOSS_LABEL_AR}: {quote.gloss_ar}
          </em>
        </p>
      ) : null}
    </div>
  );
}

/**
 * REPORT-REWRITE: the interactive report now renders the SAME structured
 * content the downloaded PDF does (`GET /audits/{id}/report-view`,
 * `tibyan.public_api.report_view.build_report_view`) — header, one plain
 * "الخلاصة" box, a six-row verdict table, ordered finding cards, ONE
 * grouped table for every "insufficient_evidence" claim, ONE global
 * "حدود هذا الفحص" box, and an appendix — instead of recomputing its own
 * grouping/outcome-state logic client-side. This is the single reason the
 * two outputs can no longer drift apart.
 */
export function ResultPage({ client, auditId, onRedirectToStatus }: ResultPageProps): JSX.Element {
  const [status, setStatus] = useState<AuditStatusResponse | null>(null);
  const [view, setView] = useState<ReportViewOut | null>(null);
  const [graph, setGraph] = useState<GraphOut | null>(null);
  const [consentMatrix, setConsentMatrix] = useState<ConsentMatrixOut | null>(null);
  const [coverage, setCoverage] = useState<CoverageOut | null>(null);
  const [observations, setObservations] = useState<ObservationsOut | undefined>(undefined);
  const [report, setReport] = useState<ReportOut | null>(null);
  const [problem, setProblem] = useState<ProblemDetail | null>(null);
  const [viewUnavailable, setViewUnavailable] = useState(false);

  useEffect(() => {
    let cancelled = false;
    async function load(): Promise<void> {
      try {
        const statusRes = await client.getAudit(auditId);
        if (cancelled) return;
        if (statusRes.status === "queued" || statusRes.status === "running") {
          onRedirectToStatus?.(auditId);
          return;
        }
        setStatus(statusRes);

        try {
          const viewRes = await client.getReportView(auditId);
          if (!cancelled) setView(viewRes);
        } catch (viewErr) {
          if (viewErr instanceof ApiProblemError) {
            if (!cancelled) setViewUnavailable(true);
          } else {
            throw viewErr;
          }
        }

        try {
          const graphRes = await client.getGraph(auditId);
          if (!cancelled) setGraph(graphRes);
        } catch (graphErr) {
          if (!(graphErr instanceof ApiProblemError)) throw graphErr;
        }
        try {
          const matrixRes = await client.getConsentMatrix(auditId);
          if (!cancelled) setConsentMatrix(matrixRes);
        } catch (matrixErr) {
          if (!(matrixErr instanceof ApiProblemError)) throw matrixErr;
        }
        try {
          const coverageRes = await client.getCoverage(auditId);
          if (!cancelled) setCoverage(coverageRes);
        } catch (coverageErr) {
          if (!(coverageErr instanceof ApiProblemError)) throw coverageErr;
        }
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
  }, [auditId, client, onRedirectToStatus]);

  if (problem) {
    return <ProblemBanner problem={problem} />;
  }
  if (!status) {
    return <p>{strings.common.loading}</p>;
  }

  return (
    <article aria-labelledby="report-heading">
      <h2 id="report-heading">{strings.result.heading}</h2>

      {view ? (
        <>
          <section aria-labelledby="header-heading" className="no-print">
            <h3 id="header-heading" className="visually-hidden">
              بيانات الفحص
            </h3>
            <p>
              الموقع: <strong>{view.header.site_domain}</strong> —{" "}
              <bdi dir="ltr">{view.header.site_url}</bdi>
            </p>
            {view.header.policy_url ? (
              <p>
                سياسة الخصوصية المحلَّلة: <bdi dir="ltr">{view.header.policy_url}</bdi> (
                {view.header.policy_source_ar})
              </p>
            ) : null}
            <p>التاريخ: {view.header.generated_at_ar}</p>
            <p>معرّف الفحص: {view.header.audit_id_short}</p>
            {view.scope ? (
              <p>
                ما الذي فُحص: عدد الصفحات المفحوصة: {view.scope.pages_opened}، {view.scope.visitor_state_ar}
                {view.scope.duration_ar ? `، المدة: ${view.scope.duration_ar}` : ""}
              </p>
            ) : null}
            {view.scope?.segments_analyzed_ar ? <p>{view.scope.segments_analyzed_ar}</p> : null}
          </section>

          <section aria-labelledby="summary-heading">
            <h3 id="summary-heading">الخلاصة</h3>
            <p>
              <strong>{view.summary.outcome_text_ar}</strong>
            </p>
            <p>عدد الادعاءات المحلَّلة: {view.summary.claims_analyzed}</p>
            {view.summary.coverage_sentence_ar ? <p>{view.summary.coverage_sentence_ar}</p> : null}
            {view.summary.coverage_buckets.length > 0 ? (
              <table>
                <tbody>
                  {view.summary.coverage_buckets.map((b) => (
                    <tr key={b.label_ar}>
                      <td>{b.label_ar}</td>
                      <td>{b.count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : null}
            <ul>
              {view.summary.verdict_counts
                .filter((c) => c.count > 0)
                .map((c) => (
                  <li key={c.kind}>
                    {c.label_ar}: {c.count}
                  </li>
                ))}
            </ul>
            <p>{view.summary.guidance_ar}</p>
          </section>

          <section aria-labelledby="verdict-table-heading">
            <h3 id="verdict-table-heading">توزيع الأحكام</h3>
            <table>
              <tbody>
                {view.summary.verdict_counts.map((row) => (
                  <tr key={row.kind} style={row.highlighted ? { fontWeight: "bold" } : undefined}>
                    <td>{row.label_ar}</td>
                    <td>{row.count}</td>
                    <td>{row.meaning_ar}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>

          {view.what_we_observed ? (
            <section aria-labelledby="what-we-observed-heading">
              <h3 id="what-we-observed-heading">ما رصدناه عن الموقع</h3>
              {view.what_we_observed.parties.length > 0 ? (
                <table>
                  <thead>
                    <tr>
                      <th>الجهة</th>
                      <th>المؤسسة</th>
                      <th>الطرف</th>
                      <th>عدد الاتصالات</th>
                    </tr>
                  </thead>
                  <tbody>
                    {view.what_we_observed.parties.map((p) => (
                      <tr key={p.domain}>
                        <td>
                          <bdi dir="ltr">{p.domain}</bdi>
                        </td>
                        <td>{p.organisation_ar ?? "—"}</td>
                        <td>{p.is_first_party ? "طرف أول (الموقع نفسه)" : "طرف ثالث"}</td>
                        <td>{p.connections}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : null}
              <p>
                كوكيز مرصودة: {view.what_we_observed.cookie_count} — عناصر تخزين محلي مرصودة:{" "}
                {view.what_we_observed.local_storage_count}
              </p>
            </section>
          ) : null}

          <ZeroActionEgressSection observations={observations} />

          <section aria-labelledby="findings-heading">
            <h3 id="findings-heading">الحالات المرصودة</h3>
            {view.findings.length === 0 ? (
              <p>{strings.result.noVerdictsYet}</p>
            ) : (
              view.findings.map((f, i) => (
                <article key={f.verdict_id}>
                  <h4>
                    {i + 1}. {f.label_ar}
                  </h4>
                  {f.quote ? (
                    <>
                      <p>ماذا تقول السياسة:</p>
                      <QuoteBlock quote={f.quote} />
                    </>
                  ) : null}
                  <p>ماذا رصدنا: {f.observed_ar}</p>
                  <p>ماذا يعني ذلك: {f.meaning_ar}</p>
                  <p>مدى الثقة: {f.confidence_ar}</p>
                  {f.finding_limitations.length > 0 ? (
                    <p>
                      ملاحظة خاصة بهذه الحالة:{" "}
                      {f.finding_limitations.map((c) => c.label_ar).join("، ")}
                    </p>
                  ) : null}
                </article>
              ))
            )}
          </section>

          {view.insufficient.length > 0 ? (
            <section aria-labelledby="insufficient-heading">
              <h3 id="insufficient-heading">ادعاءات غير قابلة للتحقق التقني</h3>
              <p>{view.insufficient[0]?.reason_ar}</p>
              <table>
                <thead>
                  <tr>
                    <th>الموضوع</th>
                    <th>الاقتباس</th>
                  </tr>
                </thead>
                <tbody>
                  {view.insufficient.map((row) => (
                    <tr key={row.topic_ar}>
                      <td>{row.topic_ar}</td>
                      <td>
                        <QuoteBlock quote={row.quote} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          ) : null}

          {view.action_guidance.length > 0 ? (
            <section aria-labelledby="action-guidance-heading">
              <h3 id="action-guidance-heading">ماذا يمكنك أن تفعل</h3>
              <ul>
                {view.action_guidance.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            </section>
          ) : null}

          <section aria-labelledby="global-limits-heading">
            <h3 id="global-limits-heading">حدود هذا الفحص</h3>
            {view.global_limits.sentences_ar.length > 0 ? (
              <ul>
                {view.global_limits.sentences_ar.map((s) => (
                  <li key={s}>{s}</li>
                ))}
              </ul>
            ) : (
              <p>لا حدود إضافية مسجَّلة لهذا الفحص.</p>
            )}
          </section>
        </>
      ) : viewUnavailable ? (
        <p>{strings.result.noVerdictsYet}</p>
      ) : (
        <p>{strings.common.loading}</p>
      )}

      {graph ? <EvidenceGraph graph={graph} /> : null}

      {consentMatrix ? <ConsentMatrixTable matrix={consentMatrix} /> : null}

      {coverage ? <CoverageSection coverage={coverage} /> : null}

      {report ? (
        <ManifestModal report={report} />
      ) : (
        <section aria-labelledby="manifest-heading" className="no-print">
          <h3 id="manifest-heading">{strings.result.manifestHeading}</h3>
          <p>{strings.result.manifestUnavailable}</p>
        </section>
      )}

      {view ? (
        <section aria-labelledby="appendix-heading">
          <h3 id="appendix-heading">ملحق تقني</h3>
          {view.appendix.codes_glossary.length > 0 ? (
            <ul>
              {view.appendix.codes_glossary.map((c) => (
                <li key={c.code}>
                  {c.code}: {c.label_ar}
                </li>
              ))}
            </ul>
          ) : null}
          <ul>
            {view.appendix.terms_glossary.map(([term, definition]) => (
              <li key={term}>
                <strong>{term}</strong>: {definition}
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <section aria-labelledby="methodology-note-heading">
        <h3 id="methodology-note-heading">{strings.result.methodologyNoteHeading}</h3>
        <p>{view?.appendix.methodology_ar ?? strings.result.methodologyNote}</p>
      </section>

      {view ? (
        <>
          <section aria-labelledby="report-pdf-heading" className="no-print">
            <h3 id="report-pdf-heading" className="visually-hidden">
              {strings.result.downloadReportPdfButton}
            </h3>
            <DownloadReportPdfButton reportPdfUrl={client.reportPdfUrl(auditId)} />
          </section>

          <section aria-labelledby="bundle-heading" className="no-print">
            <h3 id="bundle-heading" className="visually-hidden">
              {strings.result.downloadBundleButton}
            </h3>
            <DownloadBundleButton client={client} auditId={auditId} />
          </section>
        </>
      ) : null}
    </article>
  );
}
