/**
 * The side panel's screens (Analysis 6 §8.8's own table) — every one is a
 * plain presentational component: no `chrome.*` call, no network call, no
 * local state beyond what its own props/callbacks need. `App.tsx` owns
 * every side effect; these are pure render functions, testable with
 * `@testing-library/react` + jsdom alone (no chrome mock required).
 */
import type { JSX } from "react";

import type { DetectResult } from "../core/messages";
import type { LensSubmissionBody } from "../core/payload";
import { strings } from "../i18n/strings";

export function ConsentScreen({ onAccept }: { onAccept: () => void }): JSX.Element {
  return (
    <section aria-labelledby="consent-heading">
      <h1 id="consent-heading">{strings.consent.heading}</h1>
      <h2>{strings.consent.weDoHeading}</h2>
      <ul>
        {strings.consent.weDoList.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
      <h2>{strings.consent.weDontHeading}</h2>
      <ul>
        {strings.consent.weDontList.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
      <button type="button" onClick={onAccept}>
        {strings.consent.acceptButton}
      </button>
    </section>
  );
}

export function IdleScreen({ onAnalyze }: { onAnalyze: () => void }): JSX.Element {
  return (
    <section aria-labelledby="idle-heading">
      <h1 id="idle-heading">{strings.idle.heading}</h1>
      <button type="button" onClick={onAnalyze}>
        {strings.idle.analyzeButton}
      </button>
    </section>
  );
}

export function DetectionScreen({
  detection,
  onStartFullAudit,
}: {
  detection: DetectResult;
  onStartFullAudit: () => void;
}): JSX.Element {
  return (
    <section aria-labelledby="detection-heading">
      <h1 id="detection-heading">{strings.detection.heading}</h1>

      <h2>{strings.detection.policyCandidatesHeading}</h2>
      {detection.policyCandidates.length === 0 ? (
        <p>{strings.detection.noPolicyFound}</p>
      ) : (
        <ul>
          {detection.policyCandidates.map((c) => (
            <li key={c.href}>
              <a href={c.href} target="_blank" rel="noreferrer">
                {c.text || c.href}
              </a>
            </li>
          ))}
        </ul>
      )}

      <p>
        {detection.bannerHint.found
          ? strings.detection.bannerFoundLabel
          : strings.detection.bannerNotFoundLabel}
      </p>

      <h2>{strings.detection.domainsHeading}</h2>
      {detection.domainsSeen.length === 0 ? (
        <p>{strings.detection.domainsEmpty}</p>
      ) : (
        <ul>
          {detection.domainsSeen.map((d) => (
            <li key={d.etld1}>{d.etld1}</li>
          ))}
        </ul>
      )}
      <p>{strings.detection.domainsCaveat}</p>

      <button type="button" onClick={onStartFullAudit}>
        {strings.detection.startFullAuditButton}
      </button>
    </section>
  );
}

export function PreviewAckScreen({
  payload,
  attachEvidence,
  onToggleAttach,
  onSend,
  onCancel,
}: {
  payload: LensSubmissionBody | Record<string, unknown>;
  attachEvidence: boolean;
  onToggleAttach: (value: boolean) => void;
  onSend: () => void;
  onCancel: () => void;
}): JSX.Element {
  return (
    <section aria-labelledby="preview-heading">
      <h1 id="preview-heading">{strings.preview.heading}</h1>
      <p>{strings.preview.ackText}</p>
      <h2>{strings.preview.payloadHeading}</h2>
      {/* X5/AC-8.6: this is the SAME object the request body sends — no
       * second copy, no re-derivation. */}
      <pre data-testid="preview-payload">{JSON.stringify(payload, null, 2)}</pre>
      <label>
        <input
          type="checkbox"
          checked={attachEvidence}
          onChange={(e) => {
            onToggleAttach(e.target.checked);
          }}
        />
        {strings.preview.attachEvidenceLabel}
      </label>
      <button type="button" onClick={onSend}>
        {strings.preview.sendButton}
      </button>
      <button type="button" onClick={onCancel}>
        {strings.preview.cancelButton}
      </button>
    </section>
  );
}

export function ProgressScreen({
  status,
  onCancel,
}: {
  status: string;
  onCancel: () => void;
}): JSX.Element {
  const label = strings.progress.outcome[status] ?? status;
  return (
    <section aria-labelledby="progress-heading">
      <h1 id="progress-heading">{strings.progress.heading}</h1>
      <p role="status" aria-live="polite">
        {label}
      </p>
      <button type="button" onClick={onCancel}>
        {strings.progress.cancelButton}
      </button>
    </section>
  );
}

export function SummaryScreen({
  verdictCounts,
  reportUrl,
}: {
  verdictCounts: Record<string, number>;
  reportUrl: string;
}): JSX.Element {
  const entries = Object.entries(verdictCounts);
  return (
    <section aria-labelledby="summary-heading">
      <h1 id="summary-heading">{strings.summary.heading}</h1>
      <h2>{strings.summary.verdictCountsHeading}</h2>
      {/* I6: per-kind counts only, never a sum — same rule apps/web's
       * ResultPage already enforces server-side. */}
      <ul>
        {entries.map(([kind, count]) => (
          <li key={kind}>
            {kind}: {count}
          </li>
        ))}
      </ul>
      <p>{strings.summary.browserScopeNote}</p>
      <a href={reportUrl} target="_blank" rel="noreferrer">
        {strings.summary.openFullReportButton}
      </a>
    </section>
  );
}

export function SettingsScreen({
  version,
  onClearLocalData,
}: {
  version: string;
  onClearLocalData: () => void;
}): JSX.Element {
  return (
    <section aria-labelledby="settings-heading">
      <h1 id="settings-heading">{strings.settings.heading}</h1>
      <p>
        {strings.settings.versionLabel}: {version}
      </p>
      {/* R1 has no optional permissions at all (EXT-04's webRequest grant
       * is R3) — there is nothing to list/revoke here yet, disclosed
       * rather than a fake "no optional permissions" placeholder row. */}
      <button type="button" onClick={onClearLocalData}>
        {strings.settings.clearLocalDataButton}
      </button>
    </section>
  );
}

export function FailureScreen({
  reason,
  onRetry,
}: {
  reason: string;
  onRetry: () => void;
}): JSX.Element {
  return (
    <section aria-labelledby="failure-heading">
      <h1 id="failure-heading">{strings.failure.heading}</h1>
      <p>{reason}</p>
      <button type="button" onClick={onRetry}>
        {strings.failure.retryButton}
      </button>
    </section>
  );
}
