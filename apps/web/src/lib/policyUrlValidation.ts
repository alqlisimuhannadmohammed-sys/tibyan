import { strings } from "../i18n/strings";

export type PolicyUrlValidation = { ok: true; url: string } | { ok: false; errorAr: string };

/** Shared by `StatusPage`'s and `AuditsListPage`'s policy-not-found
 * recovery fields — same plain-Arabic validation (required, parses as a
 * URL, must be `https:`) in both places, so neither can silently drift
 * from the other. */
export function validatePolicyUrl(input: string): PolicyUrlValidation {
  const trimmed = input.trim();
  if (!trimmed) return { ok: false, errorAr: strings.status.policyUrlRequired };
  let parsed: URL;
  try {
    parsed = new URL(trimmed);
  } catch {
    return { ok: false, errorAr: strings.status.policyUrlInvalid };
  }
  if (parsed.protocol !== "https:") {
    return { ok: false, errorAr: strings.status.policyUrlMustBeHttps };
  }
  return { ok: true, url: trimmed };
}
