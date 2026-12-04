/**
 * Renders a real RFC 9457 `ProblemDetail` from the backend (AC the task
 * names explicitly: "reads RFC 9457 problem+json responses ... and
 * displays them meaningfully"). Never invents wording beyond `detail`
 * (server Arabic text) and the closed-code label map in `lib/problem.ts`.
 */
import { problemTitleAr } from "../lib/problem";
import type { ProblemDetail } from "../lib/problem";
import { strings } from "../i18n/strings";

/**
 * POLISH-3 item 2: `problem.links`' keys are RFC 9457 link-relation names
 * chosen by the backend for machine use (`existing`, `self`, …), not
 * reader-facing copy — rendering the bare key as the link text leaked
 * English/technical words straight onto the Arabic UI. Known relations get
 * a plain Arabic label; an unrecognized one still renders (never a dropped
 * link) using the generic fallback below rather than its raw key.
 */
const LINK_REL_LABEL_AR: Record<string, string> = {
  existing: "عرض آخر نتيجة",
  self: "عرض هذا المورد",
};

function formatRetryAfter(seconds: number): string {
  if (seconds < 60) return `بعد ${seconds} ثانية`;
  const minutes = Math.ceil(seconds / 60);
  return `بعد نحو ${minutes} ${minutes === 1 ? "دقيقة" : "دقائق"}`;
}

export function ProblemBanner({
  problem,
  onRetry,
}: {
  problem: ProblemDetail;
  onRetry?: () => void;
}): JSX.Element {
  return (
    <div className="problem-banner" role="alert">
      <p>
        <strong>{strings.errors.heading}:</strong> {problemTitleAr(problem)}
      </p>
      <p dir="auto">
        <bdi>{problem.detail}</bdi>
      </p>
      {problem.errors && problem.errors.length > 0 ? (
        <ul>
          {problem.errors.map((e, i) => (
            <li key={i}>{JSON.stringify(e)}</li>
          ))}
        </ul>
      ) : null}
      {problem.links ? (
        <ul>
          {Object.entries(problem.links).map(([key, href]) => (
            <li key={key}>
              <a href={href}>{LINK_REL_LABEL_AR[key] ?? strings.errors.genericLinkLabel}</a>
            </li>
          ))}
        </ul>
      ) : null}
      {problem.code === "recent_audit_exists" &&
      typeof problem.retry_after_seconds === "number" ? (
        <p>{strings.errors.recentAuditRetryHint} {formatRetryAfter(problem.retry_after_seconds)}.</p>
      ) : null}
      <p className="visually-hidden">
        HTTP {problem.status} — {problem.code}
      </p>
      {onRetry ? (
        <button type="button" onClick={onRetry}>
          {strings.errors.retryButton}
        </button>
      ) : null}
    </div>
  );
}
