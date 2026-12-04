/**
 * Port interfaces (Analysis 6 §8.3.1: "`ports/` # TabPort, StoragePort,
 * ApiPort, ClockPort, CryptoPort") — the ONLY boundary `background/` logic
 * depends on. `adapters/chrome.ts` implements these against real `chrome.*`
 * APIs; `background/router.test.ts` implements them against in-memory
 * fakes, so the router's message-handling logic is tested without ever
 * touching a real browser (not installable headlessly here — see the B11
 * report for the disclosed real-browser-testing limitation).
 */

export interface TabInfo {
  id: number;
  url: string | null;
}

export interface TabPort {
  getActiveTab(): Promise<TabInfo | null>;
  /** Injects `content/detect.ts` into `tabId` and returns whatever it
   * returns (EXT-01, `chrome.scripting.executeScript`). */
  runDetection(tabId: number): Promise<DetectionRawResult>;
  openSidePanel(tabId: number): Promise<void>;
}

export interface DetectionRawResult {
  policyCandidates: { href: string; text: string; confidence: "high" | "medium" | "low" }[];
  bannerHint: { found: boolean; matchedPhrase: string | null };
  domainsSeen: { host: string; etld1: string }[];
  truncated: boolean;
}

/** Per-tab ephemeral state (`chrome.storage.session`) + durable settings
 * (`chrome.storage.local`) — §8.3.2's own service-worker-restart contract:
 * "كل حالة لكل تبويب في chrome.storage.session، وكل إعداد دائم في
 * chrome.storage.local". */
export interface StoragePort {
  getSessionState(tabId: number): Promise<TabSessionState | null>;
  setSessionState(tabId: number, state: TabSessionState): Promise<void>;
  getConsentAccepted(): Promise<boolean>;
  setConsentAccepted(accepted: boolean): Promise<void>;
  getInstallToken(): Promise<string>;
}

export interface TabSessionState {
  origin: string;
  detection: DetectionRawResult | null;
  auditId: string | null;
  auditStatus: string | null;
}

export interface ApiPort {
  getMeta(): Promise<{ min_extension_version: string; supported_ack_versions: string[] }>;
  startAudit(body: unknown, idempotencyKey: string): Promise<{ audit_id: string; status: string }>;
  getAuditStatus(
    auditId: string,
  ): Promise<{ status: string; verdict_counts: Record<string, number> }>;
  submitLensEvidence(body: unknown, installToken: string): Promise<{ submission_id: string }>;
}

export interface ClockPort {
  now(): number;
  randomUuid(): string;
}
