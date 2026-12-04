import type { VerdictDetailOut, VerdictSummaryOut } from "../lib/api-types";
import { VerdictBadge } from "./VerdictBadge";
import { GateChecklist } from "./GateChecklist";
import { LimitationList } from "./LimitationList";
import { AmbiguityBasisList } from "./AmbiguityBasisList";
import { EvidenceTable } from "./EvidenceTable";
import { strings } from "../i18n/strings";

/**
 * AC-7.3: "every verdict card shows the quote, k-of-n, limitations (>=1),
 * and the full GateChecklist conditions". `k من n` (how many witnessing
 * events support it) is `evidence.length` of REAL items, not a ratio and
 * never rendered as a percentage/progress bar (I6 applies to this exact
 * "72% consistent"-shaped temptation — there is no division anywhere in
 * this component).
 */
export function VerdictCard({
  summary,
  detail,
}: {
  summary: VerdictSummaryOut;
  detail?: VerdictDetailOut;
}): JSX.Element {
  return (
    <article aria-labelledby={`verdict-${summary.verdict_id}-heading`}>
      <h3 id={`verdict-${summary.verdict_id}-heading`}>
        <VerdictBadge kind={summary.verdict} label={summary.label_ar} />
      </h3>
      <p>
        {strings.result.ceilingLabel}: <code>{summary.ceiling}</code> —{" "}
        {strings.result.directionLabel}:{" "}
        {summary.direction === "forward"
          ? strings.result.directionForward
          : strings.result.directionReverse}
      </p>

      {detail?.claim ? (
        <section aria-labelledby={`quote-${summary.verdict_id}-heading`}>
          {/* REG-04: الطبقة الأولى (الدليل التقني) — عرض منفصل عن طبقتي
              الاتساق والصلة التنظيمية أدناه (Preliminary analysis §9.1). */}
          <p className="layer-label">{strings.result.layerTechnicalLabel}</p>
          <h4 id={`quote-${summary.verdict_id}-heading`}>{strings.result.quoteHeading}</h4>
          <blockquote className="quote-block">
            <bdi dir="auto">{detail.claim.quote.text_original}</bdi>
          </blockquote>
          {detail.claim.vagueness_flags.length > 0 ? (
            <p>
              <span className="visually-hidden">{strings.result.vaguenessFlagsHeading}</span>
              {detail.claim.vagueness_flags.map((f) => (
                <span key={f.code} className="vagueness-flag-badge">
                  <bdi dir="auto">{f.label_ar}</bdi> <code>({f.code})</code>
                </span>
              ))}
            </p>
          ) : null}
        </section>
      ) : null}

      {detail ? (
        <>
          {/* REG-04: الطبقة الثانية (الاتساق مع الأدلة) — الحكم نفسه وما
              دعمه أو ما ينقصه، منفصلة عن الطبقتين الأولى والثالثة. */}
          <p className="layer-label">{strings.result.layerConsistencyLabel}</p>
          <p>
            {detail.evidence.length}{" "}
            {detail.evidence.length === 1 ? "حدث شاهد واحد" : "أحداث شاهدة"}
          </p>
          <GateChecklist unmetConditions={detail.unmet_conditions} />
          <LimitationList limitations={detail.limitations} />
          <AmbiguityBasisList basis={detail.ambiguity_basis} />
          <section aria-labelledby={`evidence-${summary.verdict_id}-heading`}>
            <h4 id={`evidence-${summary.verdict_id}-heading`}>{strings.result.evidenceHeading}</h4>
            <EvidenceTable evidence={detail.evidence} />
          </section>
          <section aria-labelledby={`review-${summary.verdict_id}-heading`}>
            <h4 id={`review-${summary.verdict_id}-heading`}>{strings.result.humanReviewHeading}</h4>
            <p>
              {detail.human_review.state === "unreviewed"
                ? strings.result.humanReviewUnreviewed
                : `${detail.human_review.state}${detail.human_review.comment ? ` — ${detail.human_review.comment}` : ""}`}
            </p>
          </section>
          <section aria-labelledby={`regulatory-${summary.verdict_id}-heading`}>
            {/* REG-04: الطبقة الثالثة (الصلة التنظيمية) — عرض منفصل تماماً
                عن طبقتي الدليل التقني والاتساق أعلاه. */}
            <p className="layer-label">{strings.result.layerRegulatoryLabel}</p>
            <h4 id={`regulatory-${summary.verdict_id}-heading`}>
              {strings.result.regulatoryHeading}
            </h4>
            {detail.regulatory_relevance.length === 0 ? (
              <p>{strings.result.regulatoryEmpty}</p>
            ) : (
              <>
                {/* Analysis 6 §7.7.9: العبارة الثابتة الظاهرة دائماً. */}
                <p>{strings.result.regulatoryDisclaimer}</p>
                <ul>
                  {detail.regulatory_relevance.map((rel) => (
                    <li key={rel.topic}>
                      <strong>
                        <bdi dir="auto">{rel.topic_label_ar ?? rel.topic}</bdi>
                      </strong>
                      {rel.refs.length === 0 ? (
                        <p>{strings.result.regulatoryNoRefYet}</p>
                      ) : (
                        <ul>
                          {rel.refs.map((ref, i) => (
                            <li key={i}>
                              <bdi dir="auto">{ref.law_name}</bdi>
                              {ref.article_ref ? ` (${ref.article_ref})` : ""}
                              {" — "}
                              <bdi dir="auto">{ref.excerpt}</bdi>
                              <br />
                              {ref.source_url ? (
                                <a href={ref.source_url} target="_blank" rel="noreferrer">
                                  {strings.result.regulatorySourceLink}
                                </a>
                              ) : null}
                              {" · "}
                              {strings.result.regulatoryVerifiedAtLabel}: {ref.verified_at}
                            </li>
                          ))}
                        </ul>
                      )}
                    </li>
                  ))}
                </ul>
              </>
            )}
          </section>
        </>
      ) : null}
    </article>
  );
}
