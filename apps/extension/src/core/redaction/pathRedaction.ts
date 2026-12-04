/**
 * TypeScript port of `packages/tibyan-common/tibyan_common/path_redaction.py`
 * — same opaque-segment heuristic, byte-for-byte identical output proven by
 * `vectors.test.ts`. Used both by the content-script's own future path
 * capture (none in R1 — EXT-04 live monitoring is R3) and by
 * `src/core/highlight` (also R3) when it re-locates a quote in the live
 * DOM; ported now so the ONE algorithm exists before either R3 consumer
 * needs it, rather than two consumers each writing their own later.
 */

const PLACEHOLDER = "{id}";
const UUID_RE = /^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$/;
const TOKEN_CHARSET_RE = /^[A-Za-z0-9_-]+$/;
const MIN_OPAQUE_LENGTH = 16;

function looksOpaque(segment: string): boolean {
  if (UUID_RE.test(segment)) {
    return true;
  }
  if (segment.length < MIN_OPAQUE_LENGTH) {
    return false;
  }
  if (!TOKEN_CHARSET_RE.test(segment)) {
    return false;
  }
  const hasDigit = /[0-9]/.test(segment);
  const hasAlpha = /[a-zA-Z]/.test(segment);
  return hasDigit || !hasAlpha || (hasDigit && hasAlpha && !segment.includes("-"));
}

export function redactPath(rawPath: string): string {
  const path = rawPath.split("?")[0]!.split("#")[0]!;
  if (!path) {
    return path;
  }
  const leadingSlash = path.startsWith("/");
  const segments = path.split("/").filter((s) => s !== "");
  const redacted = segments.map((s) => (looksOpaque(s) ? PLACEHOLDER : s));
  const rebuilt = redacted.join("/");
  return leadingSlash ? `/${rebuilt}` : rebuilt;
}
