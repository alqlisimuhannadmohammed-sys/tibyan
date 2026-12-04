/**
 * RFC 9457 mirror for the extension client, scoped to the codes B11's own
 * endpoints (`POST /audits`, `GET /meta`, `POST /lens/submissions`) can
 * actually return — a narrower list than `apps/web`'s own
 * `lib/problem.ts` (which also needs cursor/review/cancel codes this
 * side-panel flow never triggers). Kept as a separate, smaller file rather
 * than imported from `apps/web` (not a shared package today, and a
 * cross-app import would break the `apps/web`/`apps/extension` boundary
 * the workspace layout already keeps) — see `doc/DECISIONS.md` for this
 * disclosed, scoped-down duplication.
 */

export interface ExtensionProblemDetail {
  type: string;
  title: string;
  status: number;
  detail: string;
  code: string;
  errors?: Array<Record<string, unknown>> | null;
  links?: Record<string, string> | null;
  retry_after_seconds?: number | null;
}

export class LensApiError extends Error {
  readonly problem: ExtensionProblemDetail;
  constructor(problem: ExtensionProblemDetail) {
    super(problem.detail);
    this.problem = problem;
    this.name = "LensApiError";
  }
}

export class LensTransportError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "LensTransportError";
  }
}
