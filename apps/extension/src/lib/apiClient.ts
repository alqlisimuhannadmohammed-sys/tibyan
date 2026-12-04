/**
 * Implements `ports/types.ts::ApiPort` against B9's real REST surface
 * (`apps/api/tibyan/public_api/routes_{meta,audits,lens}.py`) plus B11's
 * one new route. X4/AC-8.4: every request targets exactly ONE configured
 * origin (the Tibyan backend) and never sends `credentials` — a request to
 * any other origin is simply never constructed anywhere in this file.
 */
import type { ApiPort } from "../ports/types";
import { LensApiError, LensTransportError, type ExtensionProblemDetail } from "./problem";

export interface TibyanBackendClientOptions {
  /** The one allowed origin (X4) — e.g. "https://api.tibyan.sa" or
   * "http://127.0.0.1:8000" in development. Never read from the page the
   * user is browsing. */
  baseUrl: string;
}

async function requestJson<T>(url: string, init: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, { ...init, credentials: "omit" });
  } catch (err) {
    throw new LensTransportError(err instanceof Error ? err.message : "فشل الاتصال بالخادم");
  }
  if (!response.ok) {
    let problem: ExtensionProblemDetail;
    try {
      problem = (await response.json()) as ExtensionProblemDetail;
    } catch {
      throw new LensTransportError(`HTTP ${String(response.status)} بلا جسم problem+json صالح`);
    }
    throw new LensApiError(problem);
  }
  return (await response.json()) as T;
}

export class TibyanBackendClient implements ApiPort {
  private readonly baseUrl: string;

  constructor(opts: TibyanBackendClientOptions) {
    this.baseUrl = opts.baseUrl;
  }

  private url(path: string): string {
    return `${this.baseUrl}${path}`;
  }

  async getMeta(): ReturnType<ApiPort["getMeta"]> {
    return requestJson(this.url("/api/v1/meta"), { method: "GET" });
  }

  async startAudit(body: unknown, idempotencyKey: string): ReturnType<ApiPort["startAudit"]> {
    return requestJson(this.url("/api/v1/audits"), {
      method: "POST",
      headers: { "Content-Type": "application/json", "Idempotency-Key": idempotencyKey },
      body: JSON.stringify(body),
    });
  }

  async getAuditStatus(auditId: string): ReturnType<ApiPort["getAuditStatus"]> {
    return requestJson(this.url(`/api/v1/audits/${auditId}`), { method: "GET" });
  }

  async submitLensEvidence(
    body: unknown,
    installToken: string,
  ): ReturnType<ApiPort["submitLensEvidence"]> {
    return requestJson(this.url("/api/v1/lens/submissions"), {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Install-Token": installToken,
      },
      body: JSON.stringify(body),
    });
  }
}
