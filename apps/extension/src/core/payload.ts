/**
 * X5 (Analysis 6 §8.1/§8.7): "لا إرسال دون معاينة... والحمولة المعروضة هي
 * نفسها المُرسَلة (AC-8.6)". These two functions are the ONLY place either
 * request body is constructed — the preview screen
 * (`sidepanel/screens/PreviewAckScreen.tsx`) calls `buildLensSubmissionBody`
 * to render what it shows, and `lib/apiClient.ts` calls the EXACT SAME
 * function to build what it sends. There is no second code path that could
 * ever diverge from the preview (`payload.test.ts` proves this by
 * asserting `JSON.stringify` equality between two independent calls with
 * the same input, and that the extension's full submit flow never
 * constructs the body a second time).
 */

export interface LensSubmissionInput {
  clientVersion: string;
  origin: string;
  policyUrl: string | null;
  /** Only non-empty when the user explicitly opted in on the preview
   * screen (X2/AC-8.2 default: no domains attached). */
  observedDomains: string[];
  consentAckVersion: string;
  clientFlags: { incognito: boolean; blockersDetected: boolean; truncated: boolean };
}

export interface LensSubmissionBody {
  client_version: string;
  origin: string;
  policy_url: string | null;
  observed_domains: string[];
  consent_ack_version: string;
  client_flags: { incognito: boolean; blockers_detected: boolean; truncated: boolean };
}

/** Strips a query string/fragment from `policy_url` (§8.6.2: "بلا استعلام
 * ولا جزء (`?` و`#`) افتراضياً") — the SAME rule the server independently
 * enforces (`LensSubmissionRequest._policy_url_no_query_or_fragment`), so
 * a non-conforming value never even reaches the preview, let alone the
 * request. */
export function stripQueryAndFragment(url: string | null): string | null {
  if (!url) {
    return url;
  }
  return url.split("?")[0]!.split("#")[0]!;
}

export function buildLensSubmissionBody(input: LensSubmissionInput): LensSubmissionBody {
  return {
    client_version: input.clientVersion,
    origin: input.origin,
    policy_url: stripQueryAndFragment(input.policyUrl),
    observed_domains: [...input.observedDomains].sort(),
    consent_ack_version: input.consentAckVersion,
    client_flags: {
      incognito: input.clientFlags.incognito,
      blockers_detected: input.clientFlags.blockersDetected,
      truncated: input.clientFlags.truncated,
    },
  };
}

export interface StartAuditInput {
  url: string;
  policyUrl: string | null;
  ackVersion: string;
  lensSubmissionId: string | null;
}

export interface StartAuditBody {
  mode: "live";
  url: string;
  documents: { policy_url: string | null };
  source: "lens";
  authorization: { ack_version: string; accepted: true };
  lens_submission_id: string | null;
}

/** EXT-02 ("Send to Tibyan"): the exact body `POST /api/v1/audits` expects,
 * tagged `source: "lens"` (B11's own additive field — see
 * `apps/api/tibyan/public_api/schemas.py::CreateAuditLiveRequest.source`).
 * `accepted: true` is a type-level guarantee, not a runtime check: this
 * function is only ever called from the screen that already required the
 * user's explicit click past the acknowledgement text — there is no path
 * that calls it with an un-acknowledged `false`.
 */
export function buildStartAuditBody(input: StartAuditInput): StartAuditBody {
  return {
    mode: "live",
    url: input.url,
    documents: { policy_url: stripQueryAndFragment(input.policyUrl) },
    source: "lens",
    authorization: { ack_version: input.ackVersion, accepted: true },
    lens_submission_id: input.lensSubmissionId,
  };
}
