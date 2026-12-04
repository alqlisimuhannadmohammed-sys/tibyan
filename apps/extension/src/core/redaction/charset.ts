/**
 * TypeScript port of `packages/tibyan-common/tibyan_common/charset.py` —
 * same closed six-value vocabulary and the same most-specific-first
 * matching order, proven byte-for-byte identical by `vectors.test.ts`.
 */

export const CHARSET_CLASSES = ["digits", "hex", "base64url", "alnum", "mixed", "other"] as const;
export type CharsetClass = (typeof CHARSET_CLASSES)[number];

const DIGITS_RE = /^[0-9]+$/;
const HEX_RE = /^[0-9a-fA-F]+$/;
const BASE64URL_RE = /^[A-Za-z0-9_-]+={0,2}$/;
const ALNUM_RE = /^[A-Za-z0-9]+$/;
const MIXED_RE = /^[A-Za-z0-9+/=_.~:-]+$/;

function isAsciiOnly(bytes: Uint8Array): boolean {
  return bytes.every((b) => b <= 0x7f);
}

export function classifyCharset(value: Uint8Array): CharsetClass {
  if (value.length === 0) {
    return "other";
  }
  if (!isAsciiOnly(value)) {
    return "other";
  }
  const text = new TextDecoder("ascii").decode(value);

  if (DIGITS_RE.test(text)) {
    return "digits";
  }
  if (HEX_RE.test(text)) {
    return "hex";
  }
  if (ALNUM_RE.test(text)) {
    return "alnum";
  }
  if (BASE64URL_RE.test(text) && [...text].some((c) => !/[0-9a-fA-F]/.test(c))) {
    return "base64url";
  }
  if (MIXED_RE.test(text)) {
    return "mixed";
  }
  return "other";
}
