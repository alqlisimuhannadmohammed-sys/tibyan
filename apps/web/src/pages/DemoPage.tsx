import { useEffect, useState } from "react";
import type { TibyanApiClient } from "../lib/api";
import type { AuditStatusResponse } from "../lib/api-types";
import { ApiProblemError } from "../lib/problem";
import type { ProblemDetail } from "../lib/problem";
import { ProblemBanner } from "../components/ProblemBanner";
import { ResultPage } from "./ResultPage";
import { strings } from "../i18n/strings";

export interface DemoPageProps {
  client: TibyanApiClient;
  auditId: string;
}

/**
 * WEB-10 — وضع الإعادة (Replay Mode, `/demo/:slug`, Analysis 6 §7.7.13).
 * Displays an already-saved, already-completed real audit through the
 * exact same read-only screens as `ResultPage` — no separate frontend-only
 * mock-data path (this session's "never fabricate success" rule: a
 * replayed audit is a real `GET /audits/{id}` row, read through the same
 * real `TibyanApiClient`, not an invented fixture) — behind a fixed,
 * always-visible banner stating plainly that no live scan is running now
 * (AC-7.15: «وضع الإعادة لا يجري أي فحص حيّ ويحمل الشريط الثابت»).
 *
 * This page itself exposes no "start a scan"/cancel action (Analysis:
 * «لا زر ابدأ فحصاً داخله») — `ResultPage` already has none, and the
 * global nav's own "بدء تدقيق" link is the app's chrome outside this
 * page's content, unaffected by being in replay mode.
 */
export function DemoPage({ client, auditId }: DemoPageProps): JSX.Element {
  const [status, setStatus] = useState<AuditStatusResponse | null>(null);
  const [problem, setProblem] = useState<ProblemDetail | null>(null);

  useEffect(() => {
    let cancelled = false;
    client
      .getAudit(auditId)
      .then((res) => {
        if (!cancelled) setStatus(res);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        if (err instanceof ApiProblemError) setProblem(err.problem);
      });
    return () => {
      cancelled = true;
    };
  }, [auditId, client]);

  if (problem) {
    return <ProblemBanner problem={problem} />;
  }

  return (
    <div>
      <div role="note" aria-label={strings.result.demoBannerLabel}>
        <p>
          {status
            ? `${strings.result.demoBannerPrefix} ${new Date(status.created_at).toLocaleString("ar")}. ${strings.result.demoBannerSuffix}`
            : strings.result.demoBannerSuffix}
        </p>
        {status?.mode === "lab" ? <p>{strings.result.demoSyntheticSiteBadge}</p> : null}
      </div>
      <ResultPage client={client} auditId={auditId} />
    </div>
  );
}
