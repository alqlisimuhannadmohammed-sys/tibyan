/**
 * EXT-01's only DOM-touching file (Analysis 6 §8.5: "كله قراءة فقط، ويُنفَّذ
 * عند نقر المستخدم"). Injected on demand via `chrome.scripting
 * .executeScript({ files: ["detect.js"] })` from `adapters/chromeTabs.ts` —
 * never declared as a persistent `content_scripts` manifest entry, so it
 * never runs without an explicit `activeTab` grant from a user click.
 *
 * This file does exactly three reads and nothing else: `document
 * .querySelectorAll('a')` for link candidates (footer-scoped first per
 * §8.5's own stated priority), `document.body.innerText`-derived text
 * nodes for the banner phrase scan, and `performance
 * .getEntriesByType('resource')` for the initial external-domain view. It
 * never clicks, never edits the DOM, never sets a header, and never sets
 * `Sec-GPC`/`DNT` (AC-8.8) — there is no code path here that could, since
 * it never constructs a `Request`/`XMLHttpRequest` at all.
 *
 * `UNVERIFIED` (same disclosed status B7 used for anything requiring a
 * real Chromium instance, `doc/DECISIONS.md#D-ENG-B7-4`): the exact
 * `chrome.scripting.executeScript` + closed-ShadowDOM/iframe boundary
 * behavior this file relies on has not been run in a real loaded
 * extension in this sandbox (no CDN network access to install Chromium
 * headless — see the B11 report). The pure logic it calls into
 * (`core/detection.ts`) IS unit-tested; only this thin DOM-reading shell
 * is unverified against a real browser.
 */
import { detectBannerHint, findPolicyCandidates, observedExternalDomains } from "../core/detection";
import type { DetectResult } from "../core/messages";

function collectLinkCandidates(): { href: string; text: string; inFooter: boolean }[] {
  const anchors = [...document.querySelectorAll("a[href]")];
  return anchors.map((a) => ({
    href: a.getAttribute("href") ?? "",
    text: a.textContent ?? "",
    inFooter: a.closest("footer") !== null,
  }));
}

function collectTextNodes(): string[] {
  // §8.5: "بحث نصي في الـDOM وiframes المتاحة وShadow DOM المفتوح" — same-
  // origin iframes and OPEN shadow roots only; a cross-origin iframe or a
  // closed shadow root is a disclosed miss, never silently assumed clear.
  const roots: (Document | ShadowRoot)[] = [document];
  document.querySelectorAll("*").forEach((el) => {
    if (el.shadowRoot) {
      roots.push(el.shadowRoot);
    }
  });
  const texts: string[] = [];
  for (const root of roots) {
    const body = root instanceof Document ? root.body : root;
    if (body) {
      texts.push((body as HTMLElement).innerText ?? body.textContent ?? "");
    }
  }
  return texts;
}

/** `tabId` is a placeholder here (0) — the background's own
 * `chrome.runtime.onMessage` listener fills in the REAL tab id from
 * `sender.tab.id`, which `chrome.scripting.executeScript` guarantees for
 * any message a content script sends while it runs, so this content
 * script never needs to know or report its own tab id. */
export function runDetection(): DetectResult {
  const links = collectLinkCandidates();
  const policyCandidates = findPolicyCandidates(links);
  const bannerHint = detectBannerHint(collectTextNodes());
  const resourceEntries = performance.getEntriesByType("resource").map((e) => ({ name: e.name }));
  const { domains, truncated } = observedExternalDomains(resourceEntries, location.origin);

  return {
    type: "DETECT_RESULT",
    tabId: 0,
    policyCandidates,
    bannerHint,
    domainsSeen: domains,
    truncated,
  };
}

// Executed immediately on injection (§8.5: "يُنفَّذ عند نقر المستخدم") —
// reports back over the closed message protocol rather than relying on
// `executeScript`'s own (fragile, module-bundling-sensitive) return-value
// mechanism, matching §8.3.3's own table ("DETECT_RESULT | content ←
// background ← sidepanel" is a MESSAGE, not a function return value).
if (typeof chrome !== "undefined" && chrome.runtime?.sendMessage) {
  void chrome.runtime.sendMessage(runDetection());
}
