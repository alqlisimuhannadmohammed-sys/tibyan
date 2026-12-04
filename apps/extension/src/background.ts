/**
 * The MV3 service worker entry point (B11, replacing B1's placeholder
 * stub) — wires the real `chrome.*` adapters to the pure `background
 * /router.ts`, and nothing else. No business logic lives in this file;
 * every decision `router.test.ts` already covers.
 */
import { ChromeStoragePort } from "./adapters/chromeStorage";
import { ChromeTabPort } from "./adapters/chromeTabs";
import { RealClock } from "./adapters/clock";
import { handleMessage, type RouterDeps } from "./background/router";
import { parseMessage } from "./core/messages";
import { TibyanBackendClient } from "./lib/apiClient";

// The ONE allowed backend origin (X4/AC-8.4). Production builds pin this
// to the real Tibyan API host; `TIBYAN_API_BASE_URL` lets a local
// development build point at a local backend instead, mirroring
// `apps/web`'s own dev-server proxy convention — never read from the page
// the user is browsing, never user-configurable through the UI in R1.
const API_BASE_URL: string =
  (import.meta.env.VITE_TIBYAN_API_BASE_URL as string | undefined) ?? "http://127.0.0.1:8000";

const deps: RouterDeps = {
  tabs: new ChromeTabPort(),
  storage: new ChromeStoragePort(),
  api: new TibyanBackendClient({ baseUrl: API_BASE_URL }),
  clock: new RealClock(),
};

chrome.runtime.onMessage.addListener((raw, sender, sendResponse) => {
  const message = parseMessage(raw);
  if (!message || sender.tab?.id === undefined) {
    return false; // not one of the closed message types, or no tab context — ignore
  }
  const tabId = sender.tab.id;
  handleMessage(deps, message, tabId)
    .then((response) => {
      if (response) {
        sendResponse(response);
      }
    })
    .catch(() => {
      // Never throws an unhandled rejection out of the listener — the
      // sidepanel's own request will simply time out/reject, which it
      // already handles by showing the "تعذّر إكمال الطلب" screen (8.8).
    });
  return true; // keeps the message channel open for the async `sendResponse`
});

// §8.3.2: opening the side panel needs an explicit user gesture
// (`UNVERIFIED` per Analysis 6, but designed around it regardless) — the
// toolbar icon click IS that gesture, so the panel opens directly on it
// rather than through a message round-trip.
void chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true });
