import { useId, useState } from "react";
import type { FormEvent } from "react";
import { TibyanApiClient, dailyIdempotencyKey, newIdempotencyKey } from "../lib/api";
import { ApiProblemError, ApiTransportError } from "../lib/problem";
import type { ProblemDetail } from "../lib/problem";
import { ProblemBanner } from "../components/ProblemBanner";
import { strings } from "../i18n/strings";
import type { CreateAuditRequest } from "../lib/api-types";
import {
  findRecentSubmission,
  rememberMyAudit,
  rememberSubmission,
  rememberTargetForAudit,
} from "../lib/recentSubmissions";
import { validateTargetUrl } from "../lib/urlValidation";

export interface SubmitPageProps {
  client: TibyanApiClient;
  onCreated: (auditId: string) => void;
}

/**
 * B33 TRY-IT: two real, already-authorized `*.lab` fixture hosts this
 * exact deployment's own `deploy/lab_site_server.py` serves (same ones
 * `apps/web/test-support/playwright_live_proof_b33c.py` already proved
 * reach a real `completed` LIVE-mode audit, including a real PDF, against
 * the public URL) — never a real third-party domain. Scenario A has no
 * third-party sharing at all in the real lab fixture (ground truth
 * `insufficient_evidence`, `lab/tibyan_lab/scenarios/s1_honors_reject.py`);
 * Scenario B fires a real third-party cookie before consent (ground truth
 * `direct_contradiction`, `lab/tibyan_lab/scenarios/
 * s2_id_before_consent.py`). Clicking a button only fills the real LIVE
 * mode form fields below — it never calls the API itself, so the
 * acknowledgment checkbox and the real submit button are still the
 * user's own action, and the pipeline that then runs is the exact same
 * real one every other LIVE-mode submission uses.
 */
const TRY_IT_SCENARIOS = [
  {
    id: "a",
    host: "s1_honors_reject.lab",
    labelKey: "tryItScenarioAButton" as const,
    descriptionKey: "tryItScenarioADescription" as const,
  },
  {
    id: "b",
    host: "s2_id_before_consent.lab",
    labelKey: "tryItScenarioBButton" as const,
    descriptionKey: "tryItScenarioBDescription" as const,
  },
] as const;

// FINAL-POLISH-2 item 1/2f: only sites this phase actually re-verified
// live through the public URL (see doc/phases/FINAL-POLISH-2-report.md) —
// never a site whose reliability here is only assumed.
const EXAMPLE_SITES = ["google.com", "un.org", "moh.gov.sa"] as const;

/**
 * The real start/authorization screen (`doc/PLAN.md#B10`: "شاشة البدء
 * والتفويض"). Calls B9's real `POST /api/v1/audits` — both its real
 * request variants (`mode: "live"` / `mode: "lab"`, discriminated exactly
 * as `schemas.py::CreateAuditRequest` declares). Fully keyboard-operable:
 * every control is a native `<input>`/`<select>`/`<button>`, the form
 * submits on Enter, and the authorization checkbox is a REQUIRED native
 * checkbox (not a styled div) so assistive tech announces its state for
 * free.
 */
export function SubmitPage({ client, onCreated }: SubmitPageProps): JSX.Element {
  const [mode, setMode] = useState<"live" | "lab">("live");
  const [url, setUrl] = useState("");
  const [policyUrl, setPolicyUrl] = useState("");
  const [policyText, setPolicyText] = useState("");
  const [labEtld1, setLabEtld1] = useState("");
  const [labSiteUrl, setLabSiteUrl] = useState("");
  const [labPolicyUrl, setLabPolicyUrl] = useState("");
  const [labClaimJson, setLabClaimJson] = useState("{}");
  const [accepted, setAccepted] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [problem, setProblem] = useState<ProblemDetail | null>(null);
  const [duplicatePrompt, setDuplicatePrompt] = useState<{ auditId: string } | null>(null);
  const formId = useId();

  function applyTryItScenario(host: string): void {
    setMode("live");
    setUrl(`http://${host}/`);
    setPolicyUrl("");
    setPolicyText("");
  }

  function buildLiveBody(): CreateAuditRequest {
    return {
      mode: "live",
      url,
      documents: {
        ...(policyUrl ? { policy_url: policyUrl } : {}),
        ...(policyText ? { policy_text: policyText } : {}),
      },
      // B35 (OWNER DECISION): open-target mode's own ack wording -- "the
      // user confirms the scan is for demonstrating the model and accepts
      // responsibility for the requested scan".
      authorization: { ack_version: "2026-1-open-targets", accepted },
    };
  }

  async function doSubmit(body: CreateAuditRequest, idempotencyKey: string): Promise<void> {
    setProblem(null);
    setSubmitting(true);
    try {
      const created = await client.createAudit(body, idempotencyKey);
      if (body.mode === "live") {
        rememberSubmission(body.url, body.documents?.policy_url ?? null, created.audit_id);
        rememberTargetForAudit(created.audit_id, body.url);
        rememberMyAudit(created.audit_id, body.url);
      }
      onCreated(created.audit_id);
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
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    setProblem(null);
    setDuplicatePrompt(null);
    if (mode === "lab") {
      let labClaim: Record<string, unknown> = {};
      try {
        labClaim = JSON.parse(labClaimJson) as Record<string, unknown>;
      } catch {
        setProblem({
          type: "about:blank",
          title: "validation_failed",
          status: 422,
          detail: "نص الادعاء (JSON) غير صالح.",
          code: "validation_failed",
          errors: [{ field: "labClaimJson", reason: "invalid JSON" }],
        });
        return;
      }
      const body: CreateAuditRequest = {
        mode: "lab",
        etld1: labEtld1,
        site_url: labSiteUrl,
        policy_url: labPolicyUrl,
        claim: labClaim,
        authorization: { ack_version: "2025-1", accepted },
      };
      await doSubmit(body, newIdempotencyKey());
      return;
    }

    // FINAL-ACCEPT item 1: fast, client-side-only feedback before ever
    // reaching the network — a strict subset of what the real backend SSRF
    // guard (`tibyan_scanner.ssrf.resolve_and_pin`) already refuses, never
    // a replacement for it.
    const urlCheck = validateTargetUrl(url);
    if (!urlCheck.valid) {
      setProblem({
        type: "about:blank",
        title: "validation_failed",
        status: 422,
        detail: urlCheck.errorAr ?? "عنوان الموقع غير صالح.",
        code: "validation_failed",
        errors: [{ field: "url", reason: urlCheck.errorAr ?? "invalid url" }],
      });
      return;
    }

    // Follow-up (UI-PARITY close-out) item 3: before actually submitting,
    // check this browser's own best-effort memory of an identical
    // (normalized URL + policy URL) submission made earlier today — the
    // real server-side dedup (`dailyIdempotencyKey` below) still applies
    // regardless, this is only what lets the UI show the Arabic duplicate
    // card instead of silently resubmitting.
    const existing = findRecentSubmission(url, policyUrl || null);
    if (existing) {
      setDuplicatePrompt(existing);
      return;
    }
    await doSubmit(buildLiveBody(), dailyIdempotencyKey(url, policyUrl || null));
  }

  async function handleForceNewScan(): Promise<void> {
    setDuplicatePrompt(null);
    await doSubmit(buildLiveBody(), newIdempotencyKey());
  }

  return (
    <section aria-labelledby={`${formId}-heading`}>
      <h2 id={`${formId}-heading`}>{strings.submit.heading}</h2>
      {problem ? <ProblemBanner problem={problem} /> : null}
      {duplicatePrompt ? (
        <div className="audits-list-duplicate-card" role="note">
          <p>{strings.submit.duplicateHeading}</p>
          <p>{strings.submit.duplicateExplanation}</p>
          <div className="audits-list-card-actions">
            <button
              type="button"
              data-variant="primary"
              onClick={() => {
                onCreated(duplicatePrompt.auditId);
              }}
            >
              {strings.submit.duplicateViewLatest}
            </button>
            <button type="button" disabled={submitting} onClick={() => void handleForceNewScan()}>
              {submitting ? strings.submit.submitting : strings.submit.duplicateRescan}
            </button>
          </div>
        </div>
      ) : null}
      <form onSubmit={(e) => void handleSubmit(e)}>
        {mode === "live" ? (
          <fieldset>
            <legend>{strings.submit.modeLive}</legend>
            <label htmlFor={`${formId}-url`}>{strings.submit.urlLabel}</label>
            <input
              id={`${formId}-url`}
              name="url"
              type="url"
              required
              value={url}
              placeholder={strings.submit.urlPlaceholder}
              onChange={(e) => {
                setUrl(e.target.value);
              }}
            />
            <div className="example-chips" role="group" aria-label={strings.submit.exampleChipsLabel}>
              <span>{strings.submit.exampleChipsLabel}</span>
              {EXAMPLE_SITES.map((site) => (
                <button
                  key={site}
                  type="button"
                  className="example-chip"
                  onClick={() => setUrl(`https://${site}/`)}
                >
                  {site}
                </button>
              ))}
            </div>
            <label htmlFor={`${formId}-policy-url`}>{strings.submit.policyUrlLabel}</label>
            <input
              id={`${formId}-policy-url`}
              name="policyUrl"
              type="url"
              value={policyUrl}
              onChange={(e) => {
                setPolicyUrl(e.target.value);
              }}
            />
            <label htmlFor={`${formId}-policy-text`}>{strings.submit.policyTextLabel}</label>
            <textarea
              id={`${formId}-policy-text`}
              name="policyText"
              rows={6}
              value={policyText}
              onChange={(e) => {
                setPolicyText(e.target.value);
              }}
            />
            {policyUrl && policyText ? <p role="note">{strings.submit.policyBothWarning}</p> : null}
          </fieldset>
        ) : (
          <fieldset>
            <legend>{strings.submit.modeLab}</legend>
            <label htmlFor={`${formId}-lab-etld1`}>{strings.submit.labEtld1}</label>
            <input
              id={`${formId}-lab-etld1`}
              name="labEtld1"
              type="text"
              required
              value={labEtld1}
              onChange={(e) => {
                setLabEtld1(e.target.value);
              }}
            />
            <label htmlFor={`${formId}-lab-site-url`}>{strings.submit.labSiteUrl}</label>
            <input
              id={`${formId}-lab-site-url`}
              name="labSiteUrl"
              type="url"
              required
              value={labSiteUrl}
              onChange={(e) => {
                setLabSiteUrl(e.target.value);
              }}
            />
            <label htmlFor={`${formId}-lab-policy-url`}>{strings.submit.labPolicyUrl}</label>
            <input
              id={`${formId}-lab-policy-url`}
              name="labPolicyUrl"
              type="url"
              required
              value={labPolicyUrl}
              onChange={(e) => {
                setLabPolicyUrl(e.target.value);
              }}
            />
            <label htmlFor={`${formId}-lab-claim-json`}>{strings.submit.labClaimJson}</label>
            <textarea
              id={`${formId}-lab-claim-json`}
              name="labClaimJson"
              rows={4}
              value={labClaimJson}
              onChange={(e) => {
                setLabClaimJson(e.target.value);
              }}
            />
          </fieldset>
        )}

        <div>
          <input
            id={`${formId}-ack`}
            name="ack"
            type="checkbox"
            required
            checked={accepted}
            onChange={(e) => {
              setAccepted(e.target.checked);
            }}
          />
          <label htmlFor={`${formId}-ack`}>{strings.submit.ackLabel}</label>
        </div>
        <p>{strings.submit.idempotencyNote}</p>

        <button type="submit" data-variant="primary" disabled={submitting}>
          {submitting ? strings.submit.submitting : strings.submit.submitButton}
        </button>
      </form>

      <details className="demo-disclosure">
        <summary>{strings.submit.demoDisclosureSummary}</summary>
        <div>
          <label htmlFor={`${formId}-mode`}>{strings.submit.modeLabel}</label>
          <select
            id={`${formId}-mode`}
            value={mode}
            onChange={(e) => {
              setMode(e.target.value === "lab" ? "lab" : "live");
            }}
          >
            <option value="live">{strings.submit.modeLive}</option>
            <option value="lab">{strings.submit.modeLab}</option>
          </select>
          <p>{strings.submit.tryItIntro}</p>
          <div>
            {TRY_IT_SCENARIOS.map((scenario) => (
              <div key={scenario.id}>
                <button
                  type="button"
                  onClick={() => {
                    applyTryItScenario(scenario.host);
                  }}
                >
                  {strings.submit[scenario.labelKey]}
                </button>
                <p>{strings.submit[scenario.descriptionKey]}</p>
              </div>
            ))}
          </div>
        </div>
      </details>
    </section>
  );
}
