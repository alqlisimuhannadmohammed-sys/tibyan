/**
 * TypeScript port of `apps/scanner/tibyan_scanner/redaction.py`'s
 * `RedactedValue`/`FpKeyScope` — the I7 "redaction-at-source" shape, ready
 * for EXT-04's live-monitoring capture (R3, Analysis 6 §8.10's
 * `value_fp`/`value_len`/`entropy_millibits`/`charset_class` fields).
 *
 * R1 itself never captures a raw cookie/token/storage VALUE at all — the
 * only fields `POST /api/v1/lens/submissions` ever sends are `origin`,
 * `policy_url`, and `observed_domains[]` (eTLD+1 strings, never a secret
 * value) — so I7 holds for R1 trivially (there is no raw value in scope to
 * begin with). This module exists now so R3's `OBSERVE_START` flow has the
 * same proven-safe primitive the scanner already uses, and so
 * `canary.test.ts` can prove the stronger claim directly: even if a raw
 * secret value is handed to THIS object, it never comes back out.
 */

import { classifyCharset } from "./charset";
import { entropyMillibits } from "./entropy";
import { FP_KEY_LENGTH_BYTES, fingerprint, generateFpKey } from "./fingerprint";

export interface RedactedValue {
  readonly name: string;
  readonly valueFpHex: string;
  readonly valueLen: number;
  readonly entropyMillibits: number;
  readonly charsetClass: string;
}

export class FpKeyDestroyedError extends Error {}

/** Holds one monitoring session's `fp_key` for exactly as long as it is
 * needed, same lifecycle contract as the scanner's own `FpKeyScope`: no
 * getter ever exposes the key, and `destroy()` makes further use
 * impossible. */
export class FpKeyScope {
  #fpKey: Uint8Array | null;

  constructor(fpKey: Uint8Array) {
    if (fpKey.length !== FP_KEY_LENGTH_BYTES) {
      throw new Error(`fp_key must be ${String(FP_KEY_LENGTH_BYTES)} bytes`);
    }
    this.#fpKey = fpKey;
  }

  get active(): boolean {
    return this.#fpKey !== null;
  }

  async redactValue(name: string, raw: Uint8Array): Promise<RedactedValue> {
    if (this.#fpKey === null) {
      throw new FpKeyDestroyedError("fp_key already destroyed for this scope");
    }
    const fp = await fingerprint(this.#fpKey, raw);
    return {
      name,
      valueFpHex: [...fp].map((b) => b.toString(16).padStart(2, "0")).join(""),
      valueLen: raw.length,
      entropyMillibits: entropyMillibits(raw),
      charsetClass: classifyCharset(raw),
    };
  }

  destroy(): void {
    this.#fpKey = null;
  }
}

export function newFpKeyScope(randomBytesForTests?: Uint8Array): FpKeyScope {
  return new FpKeyScope(generateFpKey(randomBytesForTests));
}
