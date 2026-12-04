/**
 * TypeScript port of `packages/tibyan-common/tibyan_common/entropy.py` —
 * byte-for-byte the same algorithm (Shannon entropy over the byte
 * alphabet, scaled to integer millibits, rounded to nearest), proven
 * identical to the Python implementation by `vectors.test.ts` (AC-8.7),
 * not merely "a plausible reimplementation in a second language".
 */

const MILLIBITS_PER_BIT = 1000;

export function shannonEntropyBits(data: Uint8Array): number {
  if (data.length === 0) {
    return 0;
  }
  const counts = new Map<number, number>();
  for (const byte of data) {
    counts.set(byte, (counts.get(byte) ?? 0) + 1);
  }
  const n = data.length;
  let entropy = 0;
  for (const count of counts.values()) {
    const p = count / n;
    entropy -= p * Math.log2(p);
  }
  return entropy;
}

export function entropyMillibits(data: Uint8Array): number {
  const totalBits = shannonEntropyBits(data) * data.length;
  return Math.round(totalBits * MILLIBITS_PER_BIT);
}
