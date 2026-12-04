/**
 * TypeScript port of `packages/tibyan-common/tibyan_common/fingerprint.py`
 * — same 16-byte HMAC-SHA256 truncation (I7's own fingerprint primitive).
 * Async (unlike the Python original) because the Web Crypto API
 * (`crypto.subtle`, available in both the MV3 service worker and the side
 * panel) is asynchronous by design — there is no synchronous HMAC in a
 * browser context. Proven byte-identical to the Python implementation by
 * `vectors.test.ts` (AC-8.7).
 */

export const FP_KEY_LENGTH_BYTES = 32;
export const FINGERPRINT_LENGTH_BYTES = 16;

export class InvalidFpKeyError extends Error {}

export async function fingerprint(fpKey: Uint8Array, value: Uint8Array): Promise<Uint8Array> {
  if (fpKey.length !== FP_KEY_LENGTH_BYTES) {
    throw new InvalidFpKeyError(
      `fp_key must be exactly ${String(FP_KEY_LENGTH_BYTES)} bytes, got ${String(fpKey.length)}`,
    );
  }
  const key = await crypto.subtle.importKey(
    "raw",
    fpKey,
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  const signature = await crypto.subtle.sign("HMAC", key, value);
  return new Uint8Array(signature).slice(0, FINGERPRINT_LENGTH_BYTES);
}

/** A fresh, random per-session key — mirrors `generate_fp_key`'s own
 * "never a fixed key in production" rule (Analysis 6 §8.10:
 * "بمفتاح k عشوائي لكل جلسة مراقبة... يبقى في الذاكرة ويُتلف عند الانتهاء").
 * `randomBytesForTests` exists ONLY for `vectors.test.ts`'s deterministic
 * fixture key — production callers must never pass it. */
export function generateFpKey(randomBytesForTests?: Uint8Array): Uint8Array {
  if (randomBytesForTests !== undefined) {
    if (randomBytesForTests.length !== FP_KEY_LENGTH_BYTES) {
      throw new InvalidFpKeyError(
        `randomBytesForTests must be exactly ${String(FP_KEY_LENGTH_BYTES)} bytes`,
      );
    }
    return randomBytesForTests;
  }
  const out = new Uint8Array(FP_KEY_LENGTH_BYTES);
  crypto.getRandomValues(out);
  return out;
}

export function bytesToHex(bytes: Uint8Array): string {
  return [...bytes].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export function hexToBytes(hex: string): Uint8Array {
  const out = new Uint8Array(hex.length / 2);
  for (let i = 0; i < out.length; i++) {
    out[i] = parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  }
  return out;
}
