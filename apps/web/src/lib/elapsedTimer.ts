/**
 * UI-THEME item 2: the audit-level elapsed timer used to never tick at all
 * (no `setInterval`-driven re-render anywhere computed it), so it only ever
 * showed whatever a one-off render happened to compute at mount time --
 * frozen, usually at "0s". `parseServerTimestamp` additionally guards
 * against a server timestamp with no trailing "Z"/offset (`Date.parse`
 * treats that as LOCAL time, not UTC, which is wrong for a server value
 * that is always UTC).
 */
export function parseServerTimestamp(value: string): number {
  const hasOffset = /[zZ]|[+-]\d{2}:?\d{2}$/.test(value);
  return Date.parse(hasOffset ? value : `${value}Z`);
}

export function formatMinutesSeconds(totalSeconds: number): string {
  const clamped = Math.max(0, Math.round(totalSeconds));
  const minutes = Math.floor(clamped / 60);
  const seconds = clamped % 60;
  return `${minutes.toString().padStart(2, "0")}:${seconds.toString().padStart(2, "0")}`;
}

/** Real elapsed seconds from a server `started`/`created` timestamp to now
 * (while still running) or to a real `finished` timestamp (once terminal,
 * where it freezes -- never kept ticking past the real end). `null` when
 * `startedAt` is missing/unparseable, so the caller can render nothing
 * rather than a fabricated "0s". */
export function computeElapsedSeconds(
  startedAt: string | null | undefined,
  finishedAt: string | null | undefined,
  now: number,
): number | null {
  if (!startedAt) return null;
  const started = parseServerTimestamp(startedAt);
  if (Number.isNaN(started)) return null;
  const end = finishedAt ? parseServerTimestamp(finishedAt) : now;
  if (Number.isNaN(end)) return null;
  return Math.max(0, (end - started) / 1000);
}
