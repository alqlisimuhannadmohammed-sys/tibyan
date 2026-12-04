/**
 * The closed internal message protocol (Analysis 6 §8.3.3) — "أي رسالة خارج
 * القائمة تُرفض". Every message a background/content/sidepanel exchange
 * uses one of these literal `type` values; `parseMessage` rejects anything
 * else rather than forwarding it, so an unexpected/malformed message from
 * a stray listener can never be silently acted on.
 */

export interface DetectRequest {
  type: "DETECT_REQUEST";
  tabId: number;
}

export interface PolicyCandidateWire {
  href: string;
  text: string;
  confidence: "high" | "medium" | "low";
}

export interface DomainSightingWire {
  host: string;
  etld1: string;
}

export interface DetectResult {
  type: "DETECT_RESULT";
  tabId: number;
  policyCandidates: PolicyCandidateWire[];
  bannerHint: { found: boolean; matchedPhrase: string | null };
  domainsSeen: DomainSightingWire[];
  truncated: boolean;
}

export interface StartAudit {
  type: "START_AUDIT";
  origin: string;
  policyUrl: string | null;
  attachEvidence: boolean;
  observedDomains: string[];
}

export interface AuditStatusMessage {
  type: "AUDIT_STATUS";
  auditId: string;
  status: string;
  stage: string | null;
}

export interface ObserveStart {
  type: "OBSERVE_START";
  tabId: number;
}

export interface ObserveStop {
  type: "OBSERVE_STOP";
  tabId: number;
}

export interface PreviewPayload {
  type: "PREVIEW_PAYLOAD";
  payload: Record<string, unknown>;
}

export type TibyanMessage =
  | DetectRequest
  | DetectResult
  | StartAudit
  | AuditStatusMessage
  | ObserveStart
  | ObserveStop
  | PreviewPayload;

const KNOWN_TYPES: ReadonlySet<TibyanMessage["type"]> = new Set([
  "DETECT_REQUEST",
  "DETECT_RESULT",
  "START_AUDIT",
  "AUDIT_STATUS",
  "OBSERVE_START",
  "OBSERVE_STOP",
  "PREVIEW_PAYLOAD",
]);

/** Returns the message narrowed to `TibyanMessage`, or `null` for anything
 * not shaped like one of the closed types above — callers must treat
 * `null` as "ignore this message", never attempt a best-effort parse. */
export function parseMessage(raw: unknown): TibyanMessage | null {
  if (
    typeof raw !== "object" ||
    raw === null ||
    !("type" in raw) ||
    typeof (raw as { type: unknown }).type !== "string"
  ) {
    return null;
  }
  const type = (raw as { type: string }).type;
  if (!KNOWN_TYPES.has(type as TibyanMessage["type"])) {
    return null;
  }
  return raw as TibyanMessage;
}
