/**
 * `ports/types.ts::StoragePort` against real `chrome.storage.session`
 * (per-tab ephemeral state, survives a service-worker restart — §8.3.2's
 * own "استعادة الحالة من `storage.session`") and `chrome.storage.local`
 * (durable settings: consent-accepted flag, the rotating install token).
 */
import type { StoragePort, TabSessionState } from "../ports/types";

const SESSION_KEY_PREFIX = "tab:";
const CONSENT_KEY = "consentAccepted";
const INSTALL_TOKEN_KEY = "installToken";

export class ChromeStoragePort implements StoragePort {
  async getSessionState(tabId: number): Promise<TabSessionState | null> {
    const key = SESSION_KEY_PREFIX + String(tabId);
    const result = await chrome.storage.session.get(key);
    return (result[key] as TabSessionState | undefined) ?? null;
  }

  async setSessionState(tabId: number, state: TabSessionState): Promise<void> {
    const key = SESSION_KEY_PREFIX + String(tabId);
    await chrome.storage.session.set({ [key]: state });
  }

  async getConsentAccepted(): Promise<boolean> {
    const result = await chrome.storage.local.get(CONSENT_KEY);
    return result[CONSENT_KEY] === true;
  }

  async setConsentAccepted(accepted: boolean): Promise<void> {
    await chrome.storage.local.set({ [CONSENT_KEY]: accepted });
  }

  async getInstallToken(): Promise<string> {
    const result = await chrome.storage.local.get(INSTALL_TOKEN_KEY);
    const existing = result[INSTALL_TOKEN_KEY] as string | undefined;
    if (existing) {
      return existing;
    }
    // §8.6.2: "رمز عشوائي بطول 128 بتاً يُولَّد عند التثبيت" — generated
    // once and persisted; ROTATION on a fixed interval (the decision the
    // analysis defers to "القرار 9.3") is explicitly NOT built in R1
    // (doc/OPEN_QUESTIONS.md) — a single stable token lives until the user
    // clears local storage or reinstalls.
    const bytes = new Uint8Array(16); // 128 bits
    crypto.getRandomValues(bytes);
    const token = [...bytes].map((b) => b.toString(16).padStart(2, "0")).join("");
    await chrome.storage.local.set({ [INSTALL_TOKEN_KEY]: token });
    return token;
  }
}
