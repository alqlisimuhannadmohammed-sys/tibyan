/**
 * Follow-up (UI-PARITY close-out) item 3: client-only (localStorage),
 * best-effort memory of "this browser already submitted this exact
 * target+policy today" — used purely to decide whether to show the
 * Arabic duplicate-submission card ("يوجد فحص سابق لهذا الموقع") BEFORE
 * resubmitting, not to replace the real server-side idempotency check
 * (`dailyIdempotencyKey` in `./api.ts`, which still protects every
 * submission at the HTTP layer regardless of what this module knows).
 * Scoped to this browser only — a different browser/device genuinely has
 * no way to know, and that is stated honestly rather than faked.
 */
import { dailyIdempotencyKey } from "./api";

const STORAGE_KEY = "tibyan:recentSubmissions";

interface RecentSubmission {
  auditId: string;
  submittedAt: string;
}

function readStore(): Record<string, RecentSubmission> {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return {};
    return JSON.parse(raw) as Record<string, RecentSubmission>;
  } catch {
    return {};
  }
}

function writeStore(store: Record<string, RecentSubmission>): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(store));
  } catch {
    // localStorage unavailable (private mode, quota, etc.) — duplicate
    // detection is simply skipped; nothing else in the app depends on it.
  }
}

export function findRecentSubmission(
  siteUrl: string,
  policyUrl: string | null | undefined,
): { auditId: string } | null {
  const key = dailyIdempotencyKey(siteUrl, policyUrl);
  const found = readStore()[key];
  return found ? { auditId: found.auditId } : null;
}

export function rememberSubmission(
  siteUrl: string,
  policyUrl: string | null | undefined,
  auditId: string,
): void {
  const key = dailyIdempotencyKey(siteUrl, policyUrl);
  const store = readStore();
  store[key] = { auditId, submittedAt: new Date().toISOString() };
  writeStore(store);
}

/** Also remembers the real site URL a given audit id was submitted for,
 * so a later "أعد الفحص" (policy-not-found recovery) resubmission can
 * reuse the same site URL without asking the user to retype it — keyed
 * by audit id, session-scoped (sessionStorage, not localStorage: this is
 * a short-lived recovery aid, not a durable record). */
export function rememberTargetForAudit(auditId: string, siteUrl: string): void {
  try {
    window.sessionStorage.setItem(`tibyan:targetFor:${auditId}`, siteUrl);
  } catch {
    // sessionStorage unavailable — the policy-not-found recovery flow
    // falls back to telling the user honestly that it cannot resubmit
    // automatically (see StatusPage.tsx).
  }
}

export function targetForAudit(auditId: string): string | null {
  try {
    return window.sessionStorage.getItem(`tibyan:targetFor:${auditId}`);
  } catch {
    return null;
  }
}

/**
 * MY-AUDITS: a durable (localStorage), browser-scoped record of every
 * audit this browser has itself submitted or rescanned — there is no
 * anonymous "my audits" concept on the real backend (`GET /api/v1/audits`
 * requires the placeholder bearer token, `doc/DECISIONS.md#D-ENG-B9-2`/
 * `#D-OWNER-6`, and there is no token-issuance flow in this phase), so
 * "تدقيقاتي" is built entirely from this list plus one real
 * `GET /audits/{id}` per remembered id — never a fabricated "my audits"
 * server response. Explicitly browser-only; never claims otherwise.
 */
const MY_AUDITS_KEY = "tibyan:myAudits";

export interface MyAuditEntry {
  auditId: string;
  siteUrl: string;
  rememberedAt: string;
}

export function listMyAudits(): MyAuditEntry[] {
  try {
    const raw = window.localStorage.getItem(MY_AUDITS_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as MyAuditEntry[];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function rememberMyAudit(auditId: string, siteUrl: string): void {
  try {
    const existing = listMyAudits().filter((entry) => entry.auditId !== auditId);
    existing.push({ auditId, siteUrl, rememberedAt: new Date().toISOString() });
    window.localStorage.setItem(MY_AUDITS_KEY, JSON.stringify(existing));
  } catch {
    // localStorage unavailable — "تدقيقاتي" simply starts empty; nothing
    // else in the app depends on this record existing.
  }
}

export function clearMyAudits(): void {
  try {
    window.localStorage.removeItem(MY_AUDITS_KEY);
  } catch {
    // nothing to clear
  }
}
