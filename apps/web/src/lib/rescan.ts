import { newIdempotencyKey } from "./api";
import type { TibyanApiClient } from "./api";
import type { AuditCreatedResponse } from "./api-types";

/** A real resubmission — `POST /api/v1/audits` with a forced-new
 * idempotency key (the user explicitly asked to rescan, so this
 * intentionally bypasses `SubmitPage`'s same-day dedup key), optionally
 * with a pasted `documents.policy_url` for the policy-not-found recovery
 * flow. Shared by `StatusPage` and `AuditsListPage` so both "أعد الفحص"
 * entry points call the exact same real endpoint the exact same way. */
export async function submitRescan(
  client: TibyanApiClient,
  siteUrl: string,
  policyUrl?: string,
): Promise<AuditCreatedResponse> {
  return client.createAudit(
    {
      mode: "live",
      url: siteUrl,
      ...(policyUrl ? { documents: { policy_url: policyUrl } } : {}),
      authorization: { ack_version: "2026-1-open-targets", accepted: true },
    },
    newIdempotencyKey(),
  );
}
