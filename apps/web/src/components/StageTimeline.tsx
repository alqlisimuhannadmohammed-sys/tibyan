import { useEffect, useState } from "react";
import type { StageInfo } from "../lib/api-types";
import { strings } from "../i18n/strings";
import { STAGE_ORDER, stageLabelAr } from "../lib/stageLabels";
import { failureReasonAr, POLICY_NOT_FOUND_CODE } from "../lib/failureReasons";

/** UI-THEME item 1: the real `stages[]` the API has sent so far only ever
 * contains stages that have STARTED -- a stage not reached yet is simply
 * absent from it. This merges that real data with the full, real pipeline
 * order (`STAGE_ORDER`) so every stage shows as a numbered step, the ones
 * not reached yet rendered honestly as "في الانتظار" (a synthesized
 * placeholder `StageInfo`, never a fabricated status/duration). */
function mergeWithFullOrder(stages: StageInfo[]): StageInfo[] {
  const byStage = new Map(stages.map((s) => [s.stage, s]));
  const known: StageInfo[] = STAGE_ORDER.map(
    (stage) =>
      byStage.get(stage) ?? {
        stage,
        status: "queued",
        failure_code: null,
        named_impact: null,
        started_at: null,
        finished_at: null,
      },
  );
  // Any real stage the fixed order doesn't name (a future/unknown stage) is
  // still shown, appended at the end -- never silently dropped.
  const extra = stages.filter((s) => !STAGE_ORDER.includes(s.stage));
  return [...known, ...extra];
}

const STATUS_LABEL_AR: Record<string, string> = {
  queued: "قيد الانتظار",
  running: "جارٍ التنفيذ",
  succeeded: "اكتملت",
  failed: "فشلت",
  degraded: "مكتملة جزئياً (مُفصَح عنه)",
};

/** Maps a real `StageInfo.status` to the (existing, non-invented) visual
 * state classes — reusing only the CSS custom properties already defined
 * in `styles.css` (`--surface-muted`/`--text`/`--border`/`--brand`/
 * `--brand-strong`/`--shadow-card`); see the `.stage-card--*` rules added
 * alongside `.stage-list` there. */
function stageStateClass(status: string): string {
  if (status === "running") return "stage-card stage-card--active";
  if (status === "succeeded" || status === "degraded") return "stage-card stage-card--complete";
  if (status === "failed") return "stage-card stage-card--failed";
  return "stage-card stage-card--pending";
}

/** Real elapsed time from `started_at` to `finished_at` (or to "now" while
 * still running) — never a fabricated/estimated duration. Formatted with
 * the same `toLocaleString("ar")`-style number convention already used
 * elsewhere in this app (`AuditsListPage`/`ResultPage`/`RegulatoryPage`),
 * i.e. plain `Intl`-formatted numbers, not hand-rolled Arabic-Indic
 * digits. */
function elapsedLabel(stage: StageInfo, now: number): string | null {
  if (!stage.started_at) return null;
  const started = Date.parse(stage.started_at);
  if (Number.isNaN(started)) return null;
  const end = stage.finished_at ? Date.parse(stage.finished_at) : now;
  if (Number.isNaN(end)) return null;
  const totalSeconds = Math.max(0, Math.round((end - started) / 1000));
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  const formatted =
    minutes > 0
      ? `${minutes.toLocaleString("ar")}:${seconds.toString().padStart(2, "0")}`
      : `${seconds.toLocaleString("ar")}ث`;
  return `${strings.status.elapsedPrefix} ${formatted}`;
}

export interface StageTimelineProps {
  stages: StageInfo[];
  /** Wired to a REAL mechanism, never a fabricated retry API: the parent
   * (`StatusPage`) navigates to the new-scan screen so the user can
   * resubmit — there is no dedicated `POST /audits/{id}/retry` endpoint
   * in `apps/api/tibyan/public_api/routes_audits.py`. */
  onRetry?: (() => void) | undefined;
  /** Follow-up (UI-PARITY close-out) item 2: a REAL resubmission
   * (`StatusPage.handleRescanWithPolicyUrl` calls the real
   * `POST /api/v1/audits` with this pasted policy URL) — no longer a
   * prefill-and-navigate shortcut. May return a promise; this component
   * only uses that to show a local "submitting" state on the button. */
  onRescanWithPolicyUrl?: ((policyUrl: string) => void | Promise<void>) | undefined;
}

/** C19's `stages[]` (name/status/failure code/named impact) rendered as a
 * live, accessible list — the ARIA live region this phase's own prompt
 * names explicitly for the SSE-driven status screen. */
export function StageTimeline({
  stages,
  onRetry,
  onRescanWithPolicyUrl,
}: StageTimelineProps): JSX.Element {
  const [policyUrlDraft, setPolicyUrlDraft] = useState("");
  const [rescanSubmitting, setRescanSubmitting] = useState(false);
  // Owner report (Axis 2 problem 2): a running stage's seconds counter
  // never actually moved -- `now` was computed once per parent re-render
  // (every ~2s, from polling), not a real tick. A dedicated 1s interval
  // here only runs while at least one stage is genuinely `running`.
  const hasRunningStage = stages.some((s) => s.status === "running");
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!hasRunningStage) return;
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, [hasRunningStage]);

  async function handleRescanClick(): Promise<void> {
    setRescanSubmitting(true);
    try {
      await onRescanWithPolicyUrl?.(policyUrlDraft);
    } finally {
      setRescanSubmitting(false);
    }
  }

  const merged = mergeWithFullOrder(stages);
  return (
    <ol className="stage-list stage-list--stepper" aria-label={strings.status.stagesHeading}>
      {merged.map((stage) => {
        const elapsed = elapsedLabel(stage, now);
        const isPolicyNotFound =
          stage.status === "failed" && stage.failure_code === POLICY_NOT_FOUND_CODE;
        return (
          <li key={stage.stage} className={stageStateClass(stage.status)}>
            <div>
              <bdi dir="auto">{stageLabelAr(stage.stage)}</bdi>
              {" — "}
              {stage.status === "queued" ? (
                strings.status.queuedPlain
              ) : (
                <>
                  {stage.status === "running" ? (
                    <span className="stage-spinner" aria-hidden="true" />
                  ) : null}
                  {STATUS_LABEL_AR[stage.status] ?? stage.status}
                </>
              )}
              {elapsed ? <span> — {elapsed}</span> : null}
              {stage.named_impact ? (
                <>
                  {" — "}
                  <span>
                    <strong>{strings.status.namedImpact}:</strong>{" "}
                    <bdi dir="auto">{stage.named_impact}</bdi>
                  </span>
                </>
              ) : null}
            </div>
            {stage.status === "failed" ? (
              isPolicyNotFound ? (
                <div className="stage-policy-not-found">
                  <p>{strings.status.policyNotFoundExplanation}</p>
                  <label>
                    {strings.status.policyUrlInputLabel}
                    <input
                      type="url"
                      value={policyUrlDraft}
                      dir="ltr"
                      onChange={(e) => setPolicyUrlDraft(e.target.value)}
                    />
                  </label>
                  <button
                    type="button"
                    disabled={!policyUrlDraft || rescanSubmitting}
                    onClick={() => void handleRescanClick()}
                  >
                    {rescanSubmitting ? strings.status.rescanSubmitting : strings.status.rescanButton}
                  </button>
                </div>
              ) : (
                <div className="stage-failure">
                  <p role="alert">{failureReasonAr(stage.failure_code)}</p>
                  {stage.failure_code ? <code>{stage.failure_code}</code> : null}
                  {onRetry ? (
                    <button type="button" onClick={onRetry}>
                      {strings.status.retryButton}
                    </button>
                  ) : null}
                </div>
              )
            ) : null}
          </li>
        );
      })}
    </ol>
  );
}
