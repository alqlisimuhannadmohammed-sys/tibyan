/**
 * The "Download Bundle" flow (EVD-05/06, R2-SCOPE.md#B14): a real `fetch`
 * against `GET /audits/{id}/bundle` (`lib/api.ts::downloadBundle`,
 * returning a real `Blob`), then a real client-side file save via a
 * synthetic `<a download>` click + `URL.createObjectURL` — the ordinary
 * browser download pattern, nothing server-rendered. A 404 (audit not
 * finalized yet) surfaces as a real `ProblemBanner`, not a silently
 * broken download link.
 */
import { useState } from "react";
import type { TibyanApiClient } from "../lib/api";
import { ApiProblemError } from "../lib/problem";
import type { ProblemDetail } from "../lib/problem";
import { ProblemBanner } from "./ProblemBanner";
import { strings } from "../i18n/strings";

export interface DownloadBundleButtonProps {
  client: TibyanApiClient;
  auditId: string;
}

export function DownloadBundleButton({ client, auditId }: DownloadBundleButtonProps): JSX.Element {
  const [pending, setPending] = useState(false);
  const [problem, setProblem] = useState<ProblemDetail | null>(null);
  const [done, setDone] = useState(false);

  async function handleClick(): Promise<void> {
    setPending(true);
    setProblem(null);
    setDone(false);
    try {
      const blob = await client.downloadBundle(auditId);
      const objectUrl = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = objectUrl;
      anchor.download = `tibyan-bundle-${auditId}.zip`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(objectUrl);
      setDone(true);
    } catch (err) {
      if (err instanceof ApiProblemError) setProblem(err.problem);
    } finally {
      setPending(false);
    }
  }

  return (
    <div>
      <button type="button" onClick={() => void handleClick()} disabled={pending}>
        {pending ? strings.result.downloadBundlePending : strings.result.downloadBundleButton}
      </button>
      {done ? <p role="status">{strings.result.downloadBundleDone}</p> : null}
      {problem ? <ProblemBanner problem={problem} /> : null}
    </div>
  );
}
