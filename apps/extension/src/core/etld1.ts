/**
 * TypeScript port of `packages/tibyan-common/tibyan_common/etld1.py` — same
 * disclosed simplification (last two dot-separated labels, no real Public
 * Suffix List; wrong for `example.co.uk`-shaped domains). Kept here rather
 * than imported from Python (there is no cross-language import story for a
 * browser extension bundle) — ported byte-for-byte from the same written
 * algorithm, not reimplemented from scratch, so both sides stay provably
 * in sync even without a shared test-vector file for this one function
 * (its own test, `etld1.test.ts`, mirrors the Python module's logic
 * directly: IP/bare-host passthrough, else last two labels).
 */

function isIpLiteral(host: string): boolean {
  // IPv4
  if (/^\d{1,3}(\.\d{1,3}){3}$/.test(host)) {
    return host.split(".").every((part) => Number(part) <= 255);
  }
  // IPv6 (very loose — this extension only ever sees literal IPs from
  // `performance.getEntriesByType('resource')` URLs, never arbitrary
  // user-typed addresses, so a loose hex/colon check is enough here).
  return /^[0-9a-f:]+$/i.test(host) && host.includes(":");
}

export function etld1(host: string): string {
  const normalized = host.trim().toLowerCase().replace(/\.$/, "");
  if (isIpLiteral(normalized)) {
    return normalized;
  }
  const labels = normalized.split(".");
  if (labels.length <= 2) {
    return normalized;
  }
  return labels.slice(-2).join(".");
}
