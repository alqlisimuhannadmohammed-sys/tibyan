/**
 * The "Download PDF" flow (B32b; TRY-IT item 2). A plain same-origin
 * `<a href>` navigation to `GET /audits/{id}/report/pdf`
 * (`lib/api.ts::reportPdfUrl`) — the server's own real `Content-
 * Disposition: attachment` header is what drives the browser's native
 * save, the same way every browser (including headless/automated ones,
 * confirmed directly this session) downloads any other attachment link.
 * Replaces an earlier `fetch` + `Blob` + `URL.createObjectURL` approach
 * (still used by `DownloadBundleButton`) that was observed, live, to not
 * reliably fire a browser "download" event for every client — a real,
 * reproducible gap, not only a test-tooling quirk.
 *
 * A 404 (`render_pdf` has not succeeded yet) is no longer intercepted in
 * JS before the click (there is no pre-flight `fetch` to intercept it
 * with) — the browser instead navigates to/downloads the real
 * `problem+json` error body directly, same honest "never a fabricated
 * empty PDF" behavior as before, just surfaced by the browser itself
 * rather than a `ProblemBanner`.
 */
import { strings } from "../i18n/strings";

export interface DownloadReportPdfButtonProps {
  reportPdfUrl: string;
}

export function DownloadReportPdfButton({
  reportPdfUrl,
}: DownloadReportPdfButtonProps): JSX.Element {
  return (
    <a href={reportPdfUrl} download="tibyan-report.pdf" data-variant="button">
      {strings.result.downloadReportPdfButton}
    </a>
  );
}
