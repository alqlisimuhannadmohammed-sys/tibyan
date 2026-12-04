/**
 * The service worker's message router (Analysis 6 §8.3.2/§8.3.3) — pure
 * dependency-injected logic (no `chrome.*` import here at all), so
 * `router.test.ts` exercises it against in-memory fakes for `TabPort`/
 * `StoragePort`/`ApiPort`/`ClockPort` without a real browser. `background
 * .ts` is the only file that wires this against the real `adapters/
 * chrome*.ts` implementations.
 *
 * §8.3.2's service-worker-restart contract ("Worker في MV3 يُنهى دورياً،
 * فلا حالة في الذاكرة") is honored structurally: this module holds no
 * module-level mutable state at all — every read/write goes through
 * `StoragePort`, so a worker restart mid-detection/mid-audit loses nothing
 * `getSessionState`/`setSessionState` didn't already persist.
 */
import { buildStartAuditBody, type StartAuditInput } from "../core/payload";
import type { ApiPort, ClockPort, DetectionRawResult, StoragePort, TabPort } from "../ports/types";
import type { AuditStatusMessage, DetectResult, StartAudit, TibyanMessage } from "../core/messages";

export interface RouterDeps {
  tabs: TabPort;
  storage: StoragePort;
  api: ApiPort;
  clock: ClockPort;
}

function toDetectResult(tabId: number, raw: DetectionRawResult): DetectResult {
  return {
    type: "DETECT_RESULT",
    tabId,
    policyCandidates: raw.policyCandidates,
    bannerHint: raw.bannerHint,
    domainsSeen: raw.domainsSeen,
    truncated: raw.truncated,
  };
}

async function handleDetectRequest(deps: RouterDeps, tabId: number): Promise<DetectResult> {
  const raw = await deps.tabs.runDetection(tabId);
  const result = toDetectResult(tabId, raw);
  const tab = await deps.tabs.getActiveTab();
  await deps.storage.setSessionState(tabId, {
    origin: tab?.url ? new URL(tab.url).origin : "",
    detection: raw,
    auditId: null,
    auditStatus: null,
  });
  return result;
}

async function handleStartAudit(
  deps: RouterDeps,
  tabId: number,
  msg: StartAudit,
): Promise<AuditStatusMessage> {
  const existing = await deps.storage.getSessionState(tabId);
  const input: StartAuditInput = {
    url: msg.origin,
    policyUrl: msg.policyUrl,
    ackVersion: "2025-1", // mirrors `apps/web`'s own SUPPORTED_ACK_VERSIONS[0] (GET /meta confirms it server-side)
    lensSubmissionId: null,
  };
  const body = buildStartAuditBody(input);
  const idempotencyKey = deps.clock.randomUuid();
  const created = await deps.api.startAudit(body, idempotencyKey);
  await deps.storage.setSessionState(tabId, {
    origin: existing?.origin ?? msg.origin,
    detection: existing?.detection ?? null,
    auditId: created.audit_id,
    auditStatus: created.status,
  });
  return { type: "AUDIT_STATUS", auditId: created.audit_id, status: created.status, stage: null };
}

/** A status POLL, not a push — the sidepanel sends `{type:"AUDIT_STATUS",
 * auditId, status:"", stage:null}` and gets the real, freshly-fetched
 * status back. Reusing the one closed `AUDIT_STATUS` message type for both
 * directions (rather than inventing a second type the protocol table in
 * Analysis 6 §8.3.3 does not list) — a real server-push alternative would
 * need the service worker to stay alive between events, which MV3 does
 * not guarantee (§8.3.2), so polling from the long-lived side panel page
 * is the real, working mechanism; see `doc/DECISIONS.md#D-ENG-B11-*`. */
async function handleAuditStatusPoll(
  deps: RouterDeps,
  tabId: number,
  msg: AuditStatusMessage,
): Promise<AuditStatusMessage> {
  const fresh = await deps.api.getAuditStatus(msg.auditId);
  const existing = await deps.storage.getSessionState(tabId);
  if (existing) {
    await deps.storage.setSessionState(tabId, { ...existing, auditStatus: fresh.status });
  }
  return { type: "AUDIT_STATUS", auditId: msg.auditId, status: fresh.status, stage: null };
}

export async function handleMessage(
  deps: RouterDeps,
  message: TibyanMessage,
  tabId: number,
): Promise<TibyanMessage | null> {
  switch (message.type) {
    case "DETECT_REQUEST":
      return handleDetectRequest(deps, tabId);
    case "START_AUDIT":
      return handleStartAudit(deps, tabId, message);
    case "AUDIT_STATUS":
      return handleAuditStatusPoll(deps, tabId, message);
    default:
      // DETECT_RESULT/OBSERVE_START/OBSERVE_STOP/PREVIEW_PAYLOAD either
      // flow the other direction or are not yet handled by the router in
      // R1 (OBSERVE_* is EXT-04, R3) — never silently mis-route them.
      return null;
  }
}
