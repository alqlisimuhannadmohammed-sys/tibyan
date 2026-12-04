/**
 * Real `EventSource`-compatible consumption of B9's real
 * `GET /api/v1/audits/{id}/stream` (`routes_audits.py::stream_audit`/
 * `_sse_event_stream`) — named `event:`/`data:`/`id:` frames exactly as
 * that module emits them (`stage` while running, `done`/`error` once
 * terminal, `: heartbeat` comment lines on idle `wait_for_notification`
 * timeouts, which the browser's native `EventSource` already skips as
 * comments per the SSE spec — no special-casing needed here).
 *
 * Uses the platform's native `EventSource` (every evergreen browser and,
 * since B10's own test harness needs one, `eventsource` as a dev-only
 * polyfill for jsdom/Node — see `vitest.setup.ts`). No bespoke
 * fetch+ReadableStream parser: the real SSE wire format this project's own
 * backend emits is the standard one, so the standard client consumes it.
 */
import type { AuditProgressEvent } from "./api-types";

export interface AuditProgressStreamHandlers {
  onStage?: (data: Record<string, unknown>) => void;
  onDone?: (data: Record<string, unknown>) => void;
  onError?: (data: Record<string, unknown>) => void;
  /** A transport-level failure (connection dropped, never reached the
   * server) — distinct from a real `"error"`-kind SSE event the server
   * itself sent. */
  onTransportError?: (ev: Event) => void;
}

export interface AuditProgressStream {
  close: () => void;
}

export function openAuditProgressStream(
  streamUrl: string,
  handlers: AuditProgressStreamHandlers,
): AuditProgressStream {
  const source = new EventSource(streamUrl);

  const forward = (kind: AuditProgressEvent["kind"]) => (ev: MessageEvent<string>) => {
    let data: Record<string, unknown>;
    try {
      data = JSON.parse(ev.data) as Record<string, unknown>;
    } catch {
      data = { raw: ev.data };
    }
    if (kind === "stage") handlers.onStage?.(data);
    else if (kind === "done") handlers.onDone?.(data);
    else handlers.onError?.(data);
  };

  source.addEventListener("stage", forward("stage"));
  source.addEventListener("done", forward("done"));
  source.addEventListener("error", forward("error"));
  source.onerror = (ev) => {
    handlers.onTransportError?.(ev);
  };

  return {
    close: () => {
      source.close();
    },
  };
}
