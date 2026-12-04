// B12b `#48`/`#33` — one-off manual verification script (NOT part of
// `npm test`/CI). The original blocker (`doc/OPEN_QUESTIONS.md#33`/`#48`,
// `doc/DECISIONS.md#D-ENG-B7-4`) was a network block preventing
// `playwright install chromium` from completing — that network access
// now works. Two further, DIFFERENT real environment issues were found
// and worked around, both disclosed in `doc/phases/B12b-report.md`:
//   1. The freshly-downloaded Playwright-bundled Chromium 131 binary
//      cannot actually launch on this machine ("side-by-side
//      configuration is incorrect" — a missing/incompatible VC++ runtime
//      dependency). Not fixed here (would mean installing a system
//      runtime, out of this task's scope and against the "never modify
//      system settings" rule) — worked around by using the real,
//      already-installed system Microsoft Edge instead (explicitly named
//      as an acceptable real target: "a real Chromium/Edge instance").
//   2. `playwright.chromium.launchPersistentContext()`'s default
//      `--remote-debugging-pipe` transport gets silently killed for
//      `msedge.exe` in this sandbox (the process launches, then the pipe
//      handshake never completes — reproduced identically even with NO
//      extension-loading flags at all, isolating it to the pipe
//      transport itself, not to extension loading). Worked around by
//      spawning Edge manually with `--remote-debugging-port` (a real TCP
//      port) and using `chromium.connectOverCDP()` instead, which DOES
//      work.
//
// With both worked around, this script actually loads the real built
// `apps/extension/dist/` unpacked extension into the real, already-
// installed Edge, confirms it loads with no manifest/console errors, and
// runs one real interaction: it injects the real `detect.js` content
// script (`chrome.scripting.executeScript`, exactly as `adapters/
// chromeTabs.ts` does on a real user click) against a real local HTML
// page with a footer "Privacy Policy" link and an "Accept all" banner
// button, and checks that the real `DETECT_RESULT` message it sends back
// genuinely found both — closing `src/content/detect.ts`'s own
// documented `UNVERIFIED` status.
import { chromium } from "playwright";
import { spawn } from "node:child_process";
import path from "node:path";
import http from "node:http";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const distPath = path.resolve(__dirname, "..", "dist");
const EDGE_EXE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const USER_DATA_DIR = `C:\\tibyan_pw_ext_check_${Date.now()}`;
const CDP_PORT = 20000 + Math.floor(Math.random() * 10000);

const TEST_PAGE = `<!doctype html>
<html lang="en">
<body>
  <div id="banner">Accept all</div>
  <footer><a href="/privacy-policy">Privacy Policy</a></footer>
</body>
</html>`;

const server = http.createServer((req, res) => {
  res.writeHead(200, { "Content-Type": "text/html" });
  res.end(TEST_PAGE);
});
await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
const port = server.address().port;
const testUrl = `http://127.0.0.1:${port}/`;

const edgeProcess = spawn(
  EDGE_EXE,
  [
    `--remote-debugging-port=${CDP_PORT}`,
    `--user-data-dir=${USER_DATA_DIR}`,
    `--disable-extensions-except=${distPath}`,
    `--load-extension=${distPath}`,
    "--no-first-run",
    "--no-default-browser-check",
    "about:blank",
  ],
  { detached: true, stdio: "ignore" },
);
edgeProcess.unref();

async function waitForCdpReady(port, timeoutMs) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const resp = await fetch(`http://127.0.0.1:${port}/json/version`);
      if (resp.ok) return true;
    } catch {
      // not up yet
    }
    await new Promise((r) => setTimeout(r, 500));
  }
  return false;
}

const cdpReady = await waitForCdpReady(CDP_PORT, 30000);
if (!cdpReady) {
  console.error(JSON.stringify({ error: "CDP port never became ready", port: CDP_PORT }));
  process.exit(1);
}

const consoleErrors = [];
const pageErrors = [];
let browser;
let result;
try {
  browser = await chromium.connectOverCDP(`http://127.0.0.1:${CDP_PORT}`);
  const context = browser.contexts()[0];
  context.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });
  context.on("pageerror", (err) => pageErrors.push(String(err)));

  let serviceWorker = context.serviceWorkers()[0];
  if (!serviceWorker) {
    serviceWorker = await context
      .waitForEvent("serviceworker", { timeout: 8000 })
      .catch(() => null);
  }
  const extensionId = serviceWorker ? serviceWorker.url().split("/")[2] : null;

  const page = await context.newPage();
  await page.goto(testUrl);
  await page.waitForLoadState("load");
  await new Promise((r) => setTimeout(r, 500));

  let detectResult = null;
  let detectError = null;
  if (serviceWorker) {
    try {
      detectResult = await serviceWorker.evaluate(async () => {
        // No "tabs" permission is granted (by design — only "activeTab",
        // matching `manifest.json`'s real permissions list), so
        // `chrome.tabs.query` redacts `url`/`title` for a tab this
        // extension was never granted `activeTab` on via a real user
        // gesture. The newest tab (highest `id`, monotonically assigned)
        // is the one this script just opened.
        const allTabs = await chrome.tabs.query({});
        const tab = allTabs.reduce(
          (best, t) => (best === null || (t.id ?? -1) > (best.id ?? -1) ? t : best),
          null,
        );
        if (!tab || tab.id === undefined) {
          throw new Error("no tabs found at all");
        }
        if (!chrome.scripting) {
          throw new Error(
            "chrome.scripting is " +
              typeof chrome.scripting +
              "; chrome keys: " +
              Object.keys(chrome).join(","),
          );
        }
        const resultPromise = new Promise((resolve, reject) => {
          const timer = setTimeout(() => {
            chrome.runtime.onMessage.removeListener(listener);
            reject(new Error("DETECT_RESULT never arrived within 5s"));
          }, 5000);
          function listener(message, sender) {
            if (sender.tab?.id === tab.id && message?.type === "DETECT_RESULT") {
              clearTimeout(timer);
              chrome.runtime.onMessage.removeListener(listener);
              resolve(message);
            }
          }
          chrome.runtime.onMessage.addListener(listener);
        });
        await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["detect.js"] });
        return resultPromise;
      });
    } catch (err) {
      detectError = String(err);
    }
  }

  result = {
    distPath,
    testUrl,
    loadedWithoutManifestError: !consoleErrors.some((e) => /manifest/i.test(e)),
    serviceWorkerStarted: Boolean(serviceWorker),
    extensionId,
    consoleErrors,
    pageErrors,
    detectResult,
    detectError,
    foundPolicyLink: Boolean(detectResult?.policyCandidates?.length > 0),
    foundBannerHint: Boolean(detectResult?.bannerHint),
  };
} finally {
  if (browser) await browser.close().catch(() => {});
  server.close();
}

console.log(JSON.stringify(result, null, 2));
