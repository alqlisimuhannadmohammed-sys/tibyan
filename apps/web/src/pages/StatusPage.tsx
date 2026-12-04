import { useEffect, useRef, useState } from "react";
import type { TibyanApiClient } from "../lib/api";
import { openAuditProgressStream } from "../lib/sse";
import type { AuditStatusResponse, StageInfo } from "../lib/api-types";
import { StageTimeline } from "../components/StageTimeline";
import { ProblemBanner } from "../components/ProblemBanner";
import type { ProblemDetail } from "../lib/problem";
import { ApiProblemError, ApiTransportError } from "../lib/problem";
import { strings } from "../i18n/strings";
import { rememberMyAudit, rememberTargetForAudit, targetForAudit } from "../lib/recentSubmissions";
import { validatePolicyUrl } from "../lib/policyUrlValidation";
import { submitRescan } from "../lib/rescan";
import { STAGE_ORDER } from "../lib/stageLabels";
import { computeElapsedSeconds, formatMinutesSeconds } from "../lib/elapsedTimer";

const TERMINAL_STATUSES = new Set(["completed", "completed_with_limitations", "failed", "canceled"]);

/** UI-THEME item 2: `started_at` on the audit itself is never actually
 * populated by the backend (confirmed real, not a guess: every completed
 * audit checked had `started_at: null`) -- `created_at` is the one
 * timestamp that is always real and present, so it is the correct basis
 * for the overall elapsed clock, not `started_at`. This is the actual root
 * cause of the timer always reading "0s": it was never wired to tick at
 * all (no periodic re-render), and the one place a per-audit elapsed value
 * could have been shown had no non-null timestamp to compute from. */
function useElapsedSeconds(
  createdAt: string | null | undefined,
  finishedAt: string | null | undefined,
  isTerminal: boolean,
): number | null {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (isTerminal) return;
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, [isTerminal]);
  return computeElapsedSeconds(createdAt, finishedAt, now);
}

export interface StatusPageProps {
  client: TibyanApiClient;
  auditId: string;
  onViewReport: (auditId: string) => void;
  /** Real recovery path for a failed stage: there is no `POST /audits/
   * {id}/retry` endpoint (`apps/api/tibyan/public_api/routes_audits.py`
   * has none), so retrying means going back to the real new-scan form. */
  onRetry?: () => void;
  /** Follow-up (UI-PARITY close-out) item 2: navigates to the newly
   * created audit's own progress screen after a real resubmission below
   * actually succeeds (`client.createAudit`, not a fabricated endpoint). */
  onRescanCreated?: (auditId: string) => void;
}

/**
 * The live-run screen (`doc/PLAN.md#B10`: "التنفيذ الحي (SSE)"). Consumes
 * B9's real `GET /audits/{id}/stream` via `lib/sse.ts`'s real
 * `EventSource` wrapper — `stage`/`done` events update real component
 * state, not a timer. The whole stage list + outcome line sits inside one
 * `aria-live="polite"` region (the accessibility requirement this
 * phase's own task names explicitly: "proper ARIA for the SSE-driven live
 * status region"), so a screen reader announces each real update as it
 * arrives, same as a sighted user watching it.
 *
 * Also polls the real `GET /audits/{id}` every two seconds as a defense-
 * in-depth fallback for as long as the audit is still `queued`/`running`
 * — a real production concern independent of testing (a dropped SSE
 * connection, a proxy that buffers `text/event-stream`, etc. must not
 * strand the user on "waiting" forever when the real status is one real
 * HTTP request away). Polling stops the moment a terminal status is
 * observed, from either source.
 */
export function StatusPage({
  client,
  auditId,
  onViewReport,
  onRetry,
  onRescanCreated,
}: StatusPageProps): JSX.Element {
  const [status, setStatus] = useState<AuditStatusResponse | null>(null);
  const [stages, setStages] = useState<StageInfo[]>([]);
  const [outcome, setOutcome] = useState<string | null>(null);
  const [connecting, setConnecting] = useState(true);
  const [problem, setProblem] = useState<ProblemDetail | null>(null);
  // UI-THEME item 3: the real readiness signal is `GET /report-view`
  // actually succeeding -- not just the audit reaching a terminal status --
  // so the "عرض التقرير" button never opens onto a report page stuck on
  // "جارٍ التحميل…" for the brief real window after the audit is terminal
  // but `render_pdf`/`finalize` row hasn't fully landed.
  const [reportReady, setReportReady] = useState(false);
  const siteUrl = targetForAudit(auditId);
  const isTerminal = outcome !== null;
  const elapsedSeconds = useElapsedSeconds(status?.created_at, status?.finished_at, isTerminal);
  const mountedAuditId = useRef(auditId);

  useEffect(() => {
    mountedAuditId.current = auditId;
    let cancelled = false;
    let pollTimer: ReturnType<typeof setInterval> | null = null;

    function applyStatus(res: AuditStatusResponse): void {
      setStatus(res);
      setStages(res.stages);
      if (res.status !== "queued" && res.status !== "running") {
        setOutcome(res.status);
        setConnecting(false);
        if (pollTimer) {
          clearInterval(pollTimer);
          pollTimer = null;
        }
      }
    }

    function pollOnce(): void {
      client
        .getAudit(auditId)
        .then((res) => {
          if (cancelled) return;
          applyStatus(res);
        })
        .catch((err: unknown) => {
          if (cancelled) return;
          if (err instanceof ApiProblemError) setProblem(err.problem);
        });
    }

    pollOnce();
    pollTimer = setInterval(pollOnce, 2000);

    const stream = openAuditProgressStream(client.streamUrl(auditId), {
      onStage: (data) => {
        if (cancelled) return;
        setConnecting(false);
        const incoming = data as unknown as StageInfo;
        setStages((prev) => {
          const next = prev.filter((s) => s.stage !== incoming.stage);
          next.push(incoming);
          return next;
        });
      },
      onDone: (data) => {
        if (cancelled) return;
        setConnecting(false);
        const outcomeValue =
          typeof data["outcome"] === "string" ? (data["outcome"] as string) : "done";
        setOutcome(outcomeValue);
      },
      onError: () => {
        if (cancelled) return;
        setConnecting(false);
      },
      onTransportError: () => {
        if (cancelled) return;
        setConnecting(false);
      },
    });

    return () => {
      cancelled = true;
      if (pollTimer) clearInterval(pollTimer);
      stream.close();
    };
  }, [auditId, client]);

  // UI-THEME item 3: once terminal, check real report-view readiness
  // (never assumed from the outcome alone). A single retry after 2s covers
  // the brief real race between the audit flipping terminal and the
  // report-view row actually being queryable -- never a polling loop.
  useEffect(() => {
    if (!isTerminal) {
      setReportReady(false);
      return;
    }
    let cancelled = false;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;
    function check(isRetry: boolean): void {
      client
        .getReportView(auditId)
        .then(() => {
          if (!cancelled) setReportReady(true);
        })
        .catch(() => {
          if (cancelled || isRetry) return;
          retryTimer = setTimeout(() => check(true), 2000);
        });
    }
    check(false);
    return () => {
      cancelled = true;
      if (retryTimer) clearTimeout(retryTimer);
    };
  }, [auditId, client, isTerminal]);

  async function handleCancel(): Promise<void> {
    try {
      await client.cancelAudit(auditId);
    } catch (err) {
      if (err instanceof ApiProblemError) setProblem(err.problem);
    }
  }

  /** Follow-up (UI-PARITY close-out) item 2: the pasted policy URL must
   * really re-run a scan — a real `POST /api/v1/audits` with the SAME
   * site URL this audit was originally submitted for plus the pasted
   * `documents.policy_url`, not a prefill-and-navigate shortcut. The
   * original site URL isn't part of `AuditStatusResponse` (confirmed by
   * reading `api-types.ts`), so it's recovered from the real, honest
   * client-only record `SubmitPage` wrote via `rememberTargetForAudit`
   * when this audit was first created. If that record isn't available
   * (e.g. this status page was opened directly/after a browser restart,
   * so this session never saw the original submission), this says so in
   * plain Arabic instead of guessing. */
  async function handleRescanWithPolicyUrl(policyUrlDraft: string): Promise<void> {
    setProblem(null);
    const validated = validatePolicyUrl(policyUrlDraft);
    if (!validated.ok) {
      setProblem({
        type: "about:blank",
        title: "validation_failed",
        status: 422,
        detail: validated.errorAr,
        code: "validation_failed",
        errors: [{ field: "policyUrl", reason: "invalid" }],
      });
      return;
    }
    const originalTarget = targetForAudit(auditId);
    if (!originalTarget) {
      setProblem({
        type: "about:blank",
        title: "rescan_target_unknown",
        status: 0,
        detail: strings.status.rescanNeedsOriginalTarget,
        code: "internal_error",
      });
      return;
    }
    try {
      const created = await submitRescan(client, originalTarget, validated.url);
      rememberTargetForAudit(created.audit_id, originalTarget);
      rememberMyAudit(created.audit_id, originalTarget);
      onRescanCreated?.(created.audit_id);
    } catch (err) {
      if (err instanceof ApiProblemError) {
        setProblem(err.problem);
      } else if (err instanceof ApiTransportError) {
        setProblem({
          type: "about:blank",
          title: "transport_error",
          status: 0,
          detail: strings.errors.transport,
          code: "internal_error",
        });
      } else {
        throw err;
      }
    }
  }

  const completedStageCount = stages.filter(
    (s) => s.status === "succeeded" || s.status === "degraded",
  ).length;
  const totalStageCount = STAGE_ORDER.length;
  const progressPct = Math.round((completedStageCount / totalStageCount) * 100);

  return (
    <section aria-labelledby="status-heading">
      <h2 id="status-heading">{strings.status.heading}</h2>
      {problem ? <ProblemBanner problem={problem} /> : null}
      <div className="status-header-card">
        {siteUrl ? (
          <p>
            <bdi dir="ltr">{siteUrl}</bdi>
          </p>
        ) : null}
        <p>
          {strings.status.auditIdLabel} <code>{auditId.slice(0, 8)}</code>
          {" — "}
          <span className={`status-chip status-chip--${status?.status ?? "queued"}`}>
            {(status && strings.status.statusChip[status.status]) ?? strings.status.queuedPlain}
          </span>
        </p>
        {elapsedSeconds !== null ? (
          <p>
            {strings.status.elapsedLabel} {formatMinutesSeconds(elapsedSeconds)}
          </p>
        ) : null}
        <p>
          {strings.status.progressLabel} {completedStageCount}/{totalStageCount}
        </p>
        <div
          className="progress-bar-track"
          role="progressbar"
          aria-valuenow={progressPct}
          aria-valuemin={0}
          aria-valuemax={100}
        >
          <div className="progress-bar-fill" style={{ width: `${progressPct}%` }} />
        </div>
      </div>
      <div aria-live="polite" aria-atomic="false" aria-label={strings.status.liveRegionLabel}>
        {connecting ? <p>{strings.status.connecting}</p> : null}
        {status?.status === "queued" && elapsedSeconds !== null && elapsedSeconds > 45 ? (
          <p role="status">{strings.status.queuedTooLong}</p>
        ) : null}
        {status?.status === "queued" &&
        typeof status.queue_position === "number" &&
        status.queue_position > 0 ? (
          <p>
            {strings.status.queuedWaitingPrefix} {status.queue_position}{" "}
            {strings.status.queuedWaitingSuffix}
          </p>
        ) : null}
        {status?.mode === "live" &&
        stages.some((stage) => stage.failure_code === "invalid_claim_spec") ? (
          <p role="alert">{strings.status.liveClaimExtractionUnavailable}</p>
        ) : null}
        <StageTimeline
          stages={stages}
          onRetry={onRetry}
          onRescanWithPolicyUrl={(policyUrl) => void handleRescanWithPolicyUrl(policyUrl)}
        />
        {outcome ? (
          <p>
            <strong>{strings.status.outcome[outcome] ?? outcome}</strong>
          </p>
        ) : null}
      </div>
      {status && (status.status === "queued" || status.status === "running") ? (
        <button type="button" onClick={() => void handleCancel()}>
          {strings.status.cancelButton}
        </button>
      ) : null}
      {outcome ? (
        reportReady ? (
          <button type="button" data-variant="primary" onClick={() => onViewReport(auditId)}>
            {strings.status.viewReport}
          </button>
        ) : (
          <button type="button" disabled>
            {strings.status.reportPreparing}
          </button>
        )
      ) : null}
    </section>
  );
}
