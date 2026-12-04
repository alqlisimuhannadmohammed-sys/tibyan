/**
 * Thin typed client over B9/B13's real `/api/v1/*` REST surface
 * (`apps/api/tibyan/public_api/routes_audits.py`/`routes_meta.py`). Every
 * path/method/field below is copied from reading those real route
 * definitions, not guessed — there is no endpoint here that the real
 * backend does not already expose. `report/pdf` (binary rendering) still
 * has no real read endpoint and is deliberately not called here;
 * `coverage` (EVD-07) gained one in B13 (`doc/OPEN_QUESTIONS.md#43`) and
 * `observations` (Stage 1 quick-fix #7, D9/AC-7.5) gained one in Stage 1 —
 * both are called below.
 */
import type {
  AuditCreatedResponse,
  AuditListPage,
  AuditStatusResponse,
  CancelResponse,
  ClaimsPage,
  ConsentMatrixOut,
  CoverageOut,
  CreateAuditRequest,
  GraphOut,
  MetaResponse,
  ObservationsOut,
  ReportOut,
  ReportViewOut,
  VerdictDetailOut,
  VerdictsPage,
} from "./api-types";
import { ApiProblemError, ApiTransportError } from "./problem";
import type { ProblemDetail } from "./problem";

export interface ApiClientOptions {
  /** Base origin, e.g. "http://127.0.0.1:8000". Empty string means
   * same-origin relative requests (the production deployment shape). */
  baseUrl?: string;
  /** The placeholder bearer token (`doc/DECISIONS.md#D-ENG-B9-2`/
   * `#D-OWNER-6`) — only `GET /api/v1/audits` ("my audits") requires it;
   * every other endpoint works fully anonymously, by design (R1). */
  apiToken?: string | null;
}

function authHeaders(opts: ApiClientOptions): HeadersInit {
  return opts.apiToken ? { Authorization: `Bearer ${opts.apiToken}` } : {};
}

async function parseProblemOrThrow(response: Response): Promise<never> {
  let problem: ProblemDetail;
  try {
    problem = (await response.json()) as ProblemDetail;
  } catch {
    throw new ApiTransportError(
      `HTTP ${String(response.status)} بلا جسم problem+json صالح من الخادم`,
    );
  }
  throw new ApiProblemError(problem);
}

async function requestJson<T>(url: string, init: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, init);
  } catch (err) {
    throw new ApiTransportError(err instanceof Error ? err.message : "فشل الاتصال بالخادم");
  }
  if (!response.ok) {
    await parseProblemOrThrow(response);
  }
  return (await response.json()) as T;
}

export class TibyanApiClient {
  private readonly baseUrl: string;
  private readonly apiToken: string | null;

  constructor(opts: ApiClientOptions = {}) {
    this.baseUrl = opts.baseUrl ?? "";
    this.apiToken = opts.apiToken ?? null;
  }

  private url(path: string): string {
    return `${this.baseUrl}${path}`;
  }

  async getMeta(): Promise<MetaResponse> {
    return requestJson<MetaResponse>(this.url("/api/v1/meta"), { method: "GET" });
  }

  async createAudit(
    body: CreateAuditRequest,
    idempotencyKey: string,
  ): Promise<AuditCreatedResponse> {
    return requestJson<AuditCreatedResponse>(this.url("/api/v1/audits"), {
      method: "POST",
      headers: { "Content-Type": "application/json", "Idempotency-Key": idempotencyKey },
      body: JSON.stringify(body),
    });
  }

  async getAudit(auditId: string): Promise<AuditStatusResponse> {
    return requestJson<AuditStatusResponse>(this.url(`/api/v1/audits/${auditId}`), {
      method: "GET",
    });
  }

  async listAudits(cursor?: string | null, limit?: number): Promise<AuditListPage> {
    const params = new URLSearchParams();
    if (cursor) params.set("cursor", cursor);
    if (limit) params.set("limit", String(limit));
    const qs = params.toString();
    return requestJson<AuditListPage>(this.url(`/api/v1/audits${qs ? `?${qs}` : ""}`), {
      method: "GET",
      headers: authHeaders({ apiToken: this.apiToken }),
    });
  }

  async listClaims(auditId: string, cursor?: string | null): Promise<ClaimsPage> {
    const params = new URLSearchParams();
    if (cursor) params.set("cursor", cursor);
    const qs = params.toString();
    return requestJson<ClaimsPage>(
      this.url(`/api/v1/audits/${auditId}/claims${qs ? `?${qs}` : ""}`),
      { method: "GET" },
    );
  }

  async listVerdicts(auditId: string, cursor?: string | null): Promise<VerdictsPage> {
    const params = new URLSearchParams();
    if (cursor) params.set("cursor", cursor);
    const qs = params.toString();
    return requestJson<VerdictsPage>(
      this.url(`/api/v1/audits/${auditId}/verdicts${qs ? `?${qs}` : ""}`),
      { method: "GET" },
    );
  }

  async getVerdict(auditId: string, verdictId: string): Promise<VerdictDetailOut> {
    return requestJson<VerdictDetailOut>(
      this.url(`/api/v1/audits/${auditId}/verdicts/${verdictId}`),
      { method: "GET" },
    );
  }

  async cancelAudit(auditId: string): Promise<CancelResponse> {
    return requestJson<CancelResponse>(this.url(`/api/v1/audits/${auditId}/cancel`), {
      method: "POST",
    });
  }

  /** `GET /audits/{id}/coverage` (EVD-07, Analysis 5 §6.12 — B13). 404
   * (thrown as `ApiProblemError`) until `build_graph` has run for this
   * audit — callers must not treat that as "coverage is 0/0", only as
   * "not computed yet". */
  async getCoverage(auditId: string): Promise<CoverageOut> {
    return requestJson<CoverageOut>(this.url(`/api/v1/audits/${auditId}/coverage`), {
      method: "GET",
    });
  }

  /** `GET /audits/{id}/consent-matrix` (CON-04/CON-06, R2-SCOPE.md#B22).
   * 404 (thrown as `ApiProblemError`) until `build_graph` has run for this
   * audit — same discipline as `getCoverage`. */
  async getConsentMatrix(auditId: string): Promise<ConsentMatrixOut> {
    return requestJson<ConsentMatrixOut>(this.url(`/api/v1/audits/${auditId}/consent-matrix`), {
      method: "GET",
    });
  }

  /** `GET /audits/{id}/observations` (Stage 1 quick-fix #7, D9/AC-7.5). Pure
   * display data, never gated behind `build_graph` — a real 200 with
   * `rows: []` is the honest answer for an audit with none recorded, not a
   * 404 (unlike `getCoverage`/`getConsentMatrix`). */
  async getObservations(auditId: string): Promise<ObservationsOut> {
    return requestJson<ObservationsOut>(this.url(`/api/v1/audits/${auditId}/observations`), {
      method: "GET",
    });
  }

  /** `GET /audits/{id}/report` (B12b `#42`, extended B15a/B32a). 404
   * (thrown as `ApiProblemError`) until `run_build_report` has run for
   * this audit — the manifest/hash-chain summary (`sha256_hex`,
   * `template_version`) only exists once that real row has been written,
   * never fabricated client-side before then. */
  async getReport(auditId: string): Promise<ReportOut> {
    return requestJson<ReportOut>(this.url(`/api/v1/audits/${auditId}/report`), {
      method: "GET",
    });
  }

  /** REPORT-REWRITE: the structured report content, identical to the PDF
   * (see `ReportViewOut`'s own docstring). 404 until a real `core.reports`
   * row exists, same as `getReport` above. */
  async getReportView(auditId: string): Promise<ReportViewOut> {
    return requestJson<ReportViewOut>(this.url(`/api/v1/audits/${auditId}/report-view`), {
      method: "GET",
    });
  }

  /** The real SSE URL — `lib/sse.ts`'s `AuditProgressStream` is the thing
   * that actually opens it; kept here only so callers never hand-build the
   * path themselves. */
  streamUrl(auditId: string): string {
    return this.url(`/api/v1/audits/${auditId}/stream`);
  }

  /** `GET /audits/{id}/graph` (EVD-02, R2-SCOPE.md#B14). 404 (thrown as
   * `ApiProblemError`) until `build_graph` has run for this audit. */
  async getGraph(auditId: string): Promise<GraphOut> {
    return requestJson<GraphOut>(this.url(`/api/v1/audits/${auditId}/graph`), {
      method: "GET",
    });
  }

  /** `GET /audits/{id}/bundle` (EVD-05/06, R2-SCOPE.md#B14) — fetches the
   * real ZIP bytes as a `Blob` (never a hand-built `<a href>` straight at
   * the API URL: a real `fetch` lets the caller surface a real
   * `ApiProblemError` for a 404 "not finalized yet" audit, the same way
   * every other read here does, instead of silently handing the browser a
   * problem+json body to "download" as if it were a ZIP). */
  async downloadBundle(auditId: string): Promise<Blob> {
    let response: Response;
    try {
      response = await fetch(this.url(`/api/v1/audits/${auditId}/bundle`), { method: "GET" });
    } catch (err) {
      throw new ApiTransportError(err instanceof Error ? err.message : "فشل الاتصال بالخادم");
    }
    if (!response.ok) {
      await parseProblemOrThrow(response);
    }
    return response.blob();
  }

  /** `GET /audits/{id}/report/pdf` (B32b). TRY-IT/B33 TRY-IT item 2: the
   * real, reliable way to get a browser to actually save this file across
   * every browser (including headless/automated ones, confirmed directly
   * this session) is a plain same-origin navigation to this URL — the
   * server's own `Content-Disposition: attachment` header is what drives
   * the native save, not JS. The earlier `fetch` + `Blob` +
   * `URL.createObjectURL` approach (same pattern `downloadBundle` above
   * still uses) was observed, live, to not reliably fire a browser
   * "download" event for every client (a real, reproducible gap, not
   * only a test-tooling quirk) — this URL is used directly as an `<a
   * href>` by `DownloadReportPdfButton` instead of being fetched in JS. */
  reportPdfUrl(auditId: string): string {
    return this.url(`/api/v1/audits/${auditId}/report/pdf`);
  }
}

export function newIdempotencyKey(): string {
  return crypto.randomUUID();
}

/** A stable (non-cryptographic) 32-bit hash — only used to turn an
 * arbitrary-length normalized string into a short, header-safe,
 * deterministic token for `Idempotency-Key`. Never used for anything
 * security-sensitive. */
function fnv1aHex(input: string): string {
  let hash = 0x811c9dc5;
  for (let i = 0; i < input.length; i += 1) {
    hash ^= input.charCodeAt(i);
    hash = Math.imul(hash, 0x01000193);
  }
  return (hash >>> 0).toString(16).padStart(8, "0");
}

/** Lowercases + trims + drops a single trailing slash so
 * `https://Example.com/` and `https://example.com` collapse to the same
 * key — a real (if deliberately simple) normalization, not a no-op. */
export function normalizeUrlForIdempotency(url: string): string {
  const trimmed = url.trim().toLowerCase();
  return trimmed.endsWith("/") && trimmed.length > 1 ? trimmed.slice(0, -1) : trimmed;
}

/** Follow-up (UI-PARITY close-out) item 3: a deterministic key derived
 * from (normalized site URL + policy URL + calendar day), so the real
 * backend idempotency mechanism (`ops.idempotency_keys`, confirmed live:
 * the same key returns the same `audit_id` instead of creating a second
 * audit) actually dedupes a same-target resubmission on the same day,
 * instead of every submit minting a fresh random key that could never
 * collide. An explicit "إعادة الفحص" (rescan) action still uses
 * `newIdempotencyKey()` to force a genuinely new audit. */
export function dailyIdempotencyKey(siteUrl: string, policyUrl: string | null | undefined): string {
  const day = new Date().toISOString().slice(0, 10);
  const parts = [normalizeUrlForIdempotency(siteUrl), normalizeUrlForIdempotency(policyUrl ?? ""), day];
  return `det-${fnv1aHex(parts.join("|"))}`;
}
