/**
 * `ports/types.ts::TabPort` against the real `chrome.tabs`/
 * `chrome.scripting`/`chrome.sidePanel` APIs. The ONLY file in this
 * package that calls `chrome.scripting.executeScript` — `background
 * /router.ts` never touches `chrome.*` directly, only this adapter.
 */
import type { DetectionRawResult, TabInfo, TabPort } from "../ports/types";

const DETECT_TIMEOUT_MS = 5000;

export class ChromeTabPort implements TabPort {
  async getActiveTab(): Promise<TabInfo | null> {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab || tab.id === undefined) {
      return null;
    }
    return { id: tab.id, url: tab.url ?? null };
  }

  async runDetection(tabId: number): Promise<DetectionRawResult> {
    const resultPromise = new Promise<DetectionRawResult>((resolve, reject) => {
      const timer = setTimeout(() => {
        chrome.runtime.onMessage.removeListener(listener);
        reject(new Error("DETECT_RESULT timed out"));
      }, DETECT_TIMEOUT_MS);

      function listener(message: unknown, sender: chrome.runtime.MessageSender): void {
        if (
          sender.tab?.id === tabId &&
          typeof message === "object" &&
          message !== null &&
          (message as { type?: string }).type === "DETECT_RESULT"
        ) {
          clearTimeout(timer);
          chrome.runtime.onMessage.removeListener(listener);
          const m = message as DetectionRawResult;
          resolve({
            policyCandidates: m.policyCandidates,
            bannerHint: m.bannerHint,
            domainsSeen: m.domainsSeen,
            truncated: m.truncated,
          });
        }
      }
      chrome.runtime.onMessage.addListener(listener);
    });

    // X7/EXT-01: injected only on this explicit call (a user click already
    // routed here through `background/router.ts`), never declared as a
    // persistent content script — `activeTab` is the only permission this
    // needs.
    await chrome.scripting.executeScript({ target: { tabId }, files: ["detect.js"] });
    return resultPromise;
  }

  async openSidePanel(tabId: number): Promise<void> {
    await chrome.sidePanel.open({ tabId });
  }
}
