// jsdom has no native `EventSource` (it is a browser-only API every real
// deployment target of this app DOES have) — `eventsource` is a real W3C
// EventSource-API-compatible client used only so `lib/sse.ts`'s SSE code
// is exercised through the exact same public API it uses in a real
// browser, instead of a bespoke test-only stub.
import "@testing-library/jest-dom/vitest";
import { afterEach, expect } from "vitest";
import { toHaveNoViolations } from "jest-axe";
import { EventSource } from "eventsource";

expect.extend(toHaveNoViolations);

// jsdom's localStorage/sessionStorage are real, persistent-within-the-same-
// document stores — unlike the DOM (which @testing-library/react's
// afterEach(cleanup) already resets per test), they are NOT reset between
// tests in the same file by default. Several real, intentional features
// now use them (`lib/recentSubmissions.ts`'s same-day duplicate-submission
// memory, `StatusPage`'s session-scoped original-target record), so without
// this a later test can observe an earlier test's writes and see a false
// "duplicate" — a real bug class in the app too if a browser profile is
// ever shared, just made deterministic and quiet here instead of flaky.
afterEach(() => {
  window.localStorage.clear();
  window.sessionStorage.clear();
});

if (typeof globalThis.EventSource === "undefined") {
  // @ts-expect-error -- jsdom's lib.dom types declare EventSource but the
  // runtime does not provide one; this assigns the real polyfill class.
  globalThis.EventSource = EventSource;
}
