import { useEffect, useState } from "react";
import type { TibyanApiClient } from "../lib/api";
import type {
  AuditStatusResponse,
  VerdictDetailOut,
  VerdictSummaryOut,
} from "../lib/api-types";
import { ApiProblemError } from "../lib/problem";
import type { ProblemDetail } from "../lib/problem";
import { ProblemBanner } from "../components/ProblemBanner";
import { VerdictBadge } from "../components/VerdictBadge";
import { strings } from "../i18n/strings";

export interface RegulatoryPageProps {
  client: TibyanApiClient;
  auditId: string;
}

/**
 * Task 5 — "الصلة التنظيمية" screen (`#/regulatory/:auditId`), replacing
 * the `ResultPage` placeholder wired in task 2. Real data only: every
 * `topic`/`topic_label_ar`/`law_name`/`article_ref`/`excerpt`/`source_url`/
 * `verified_at` rendered here comes verbatim from `VerdictDetailOut.
 * regulatory_relevance` (B16, REG-03) — never invented, never paraphrased
 * (I3: the model/UI never authors a law name or article number). Mirrors
 * `EvidencePage`'s per-audit fetch pattern (same `getAudit`/`listVerdicts`/
 * `getVerdict` calls, no duplicated client logic).
 */
export function RegulatoryPage({ client, auditId }: RegulatoryPageProps): JSX.Element {
  const [status, setStatus] = useState<AuditStatusResponse | null>(null);
  const [verdicts, setVerdicts] = useState<VerdictSummaryOut[]>([]);
  const [details, setDetails] = useState<Record<string, VerdictDetailOut>>({});
  const [problem, setProblem] = useState<ProblemDetail | null>(null);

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

  if (problem) {
    return <ProblemBanner problem={problem} />;
  }
  if (!status) {
    return <p>{strings.common.loading}</p>;
  }

  const hasAnyRegulatoryData = verdicts.some(
    (v) => (details[v.verdict_id]?.regulatory_relevance.length ?? 0) > 0,
  );

  return (
    <article aria-labelledby="regulatory-page-heading">
      <h2 id="regulatory-page-heading">{strings.regulatory.heading}</h2>
      <p>{strings.regulatory.intro}</p>

      {/* Mandatory, unmissable "not legal advice" disclaimer (always
          rendered — never conditioned on data availability). */}
      <section aria-labelledby="regulatory-disclaimer-heading" className="regulatory-disclaimer">
        <h3 id="regulatory-disclaimer-heading">{strings.regulatory.disclaimerHeading}</h3>
        <p>
          <strong>{strings.regulatory.disclaimerText}</strong>
        </p>
      </section>

      {verdicts.length === 0 ? (
        <p role="status">{strings.regulatory.noFindingsAtAll}</p>
      ) : !hasAnyRegulatoryData ? (
        <p role="status">{strings.regulatory.noRegulatoryDataForAudit}</p>
      ) : (
        <section aria-labelledby="regulatory-findings-heading">
          <h3 id="regulatory-findings-heading">{strings.regulatory.findingsHeading}</h3>
          {verdicts.map((v) => {
            const detail = details[v.verdict_id];
            const relevance = detail?.regulatory_relevance ?? [];
            return (
              <section
                key={v.verdict_id}
                aria-labelledby={`regulatory-finding-${v.verdict_id}-heading`}
              >
                <h4 id={`regulatory-finding-${v.verdict_id}-heading`}>
                  <VerdictBadge kind={v.verdict} label={v.label_ar} />
                </h4>
                {relevance.length === 0 ? (
                  <p role="status">{strings.regulatory.noDataForFinding}</p>
                ) : (
                  relevance.map((rel) => (
                    <section
                      key={rel.topic}
                      aria-labelledby={`regulatory-topic-${v.verdict_id}-${rel.topic}-heading`}
                    >
                      <h5 id={`regulatory-topic-${v.verdict_id}-${rel.topic}-heading`}>
                        {rel.topic_label_ar ?? rel.topic}
                      </h5>
                      {rel.refs.length === 0 ? (
                        <p role="status">{strings.regulatory.noDataForFinding}</p>
                      ) : (
                        <ul>
                          {rel.refs.map((ref, index) => (
                            <li key={`${rel.topic}-${index}`}>
                              <dl>
                                <dt>{strings.regulatory.lawNameLabel}</dt>
                                <dd>{ref.law_name}</dd>
                                {ref.article_ref ? (
                                  <>
                                    <dt>{strings.regulatory.articleRefLabel}</dt>
                                    <dd>{ref.article_ref}</dd>
                                  </>
                                ) : null}
                                <dt>{strings.regulatory.excerptLabel}</dt>
                                <dd>
                                  <blockquote cite={ref.source_url ?? undefined}>
                                    «{ref.excerpt}»
                                  </blockquote>
                                </dd>
                                {ref.source_url ? (
                                  <>
                                    <dt>{strings.regulatory.sourceLabel}</dt>
                                    <dd>
                                      <a href={ref.source_url} target="_blank" rel="noopener noreferrer">
                                        {strings.regulatory.sourceLinkText} ({ref.law_name})
                                      </a>
                                    </dd>
                                  </>
                                ) : null}
                                <dt>{strings.regulatory.verifiedAtLabel}</dt>
                                <dd>
                                  <time dateTime={ref.verified_at}>
                                    {new Date(ref.verified_at).toLocaleString("ar")}
                                  </time>
                                </dd>
                              </dl>
                            </li>
                          ))}
                        </ul>
                      )}
                    </section>
                  ))
                )}
              </section>
            );
          })}
        </section>
      )}
    </article>
  );
}
