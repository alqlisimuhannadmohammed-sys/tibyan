import { useEffect, useRef, useState } from "react";
import type { ReportOut } from "../lib/api-types";
import { strings } from "../i18n/strings";

export interface ManifestModalProps {
  report: ReportOut;
}

/**
 * B32a Part B (manifest/hash-chain summary) turned into a modal dialog.
 * Shows ONLY fields that really exist on the real `ReportOut` DTO
 * (`lib/api-types.ts`): `format`, `template_version`, `sha256_hex`,
 * `created_at`. The hackathon demo's manifest modal
 * (`tibyan-hackathon-demo.html`) also shows `manifest_id`, `scan_id`,
 * `node_pool`, `browser_engine`, `silent_window_ms`, `configuration_hash`,
 * `evidence_hash_chain_tip` — none of those fields exist on the real B9
 * `ReportOut` response, so none of them are rendered here (no invented
 * data, per CLAUDE.md's "لا يُخترع" rule).
 */
export function ManifestModal({ report }: ManifestModalProps): JSX.Element {
  const [open, setOpen] = useState(false);
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const triggerRef = useRef<HTMLButtonElement | null>(null);

  function close(): void {
    setOpen(false);
    triggerRef.current?.focus();
  }

  useEffect(() => {
    if (!open) return;
    const dialogNode = dialogRef.current;
    const focusable = dialogNode?.querySelectorAll<HTMLElement>(
      'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])',
    );
    const first = focusable?.[0];
    first?.focus();

    function onKeyDown(event: KeyboardEvent): void {
      if (event.key === "Escape") {
        event.preventDefault();
        close();
        return;
      }
      if (event.key !== "Tab" || !focusable || focusable.length === 0) return;
      const firstEl = focusable[0];
      const lastEl = focusable[focusable.length - 1];
      if (!firstEl || !lastEl) return;
      if (event.shiftKey && document.activeElement === firstEl) {
        event.preventDefault();
        lastEl.focus();
      } else if (!event.shiftKey && document.activeElement === lastEl) {
        event.preventDefault();
        firstEl.focus();
      }
    }

    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open]);

  return (
    <section aria-labelledby="manifest-heading" className="no-print">
      <h3 id="manifest-heading">{strings.result.manifestHeading}</h3>
      <button
        type="button"
        ref={triggerRef}
        onClick={() => setOpen(true)}
        aria-haspopup="dialog"
      >
        {strings.result.manifestOpenButton}
      </button>

      {open ? (
        <div
          className="modal-backdrop"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) close();
          }}
        >
          <div
            ref={dialogRef}
            role="dialog"
            aria-modal="true"
            aria-labelledby="manifest-modal-heading"
            className="modal-dialog"
          >
            <h4 id="manifest-modal-heading">{strings.result.manifestHeading}</h4>
            <ul>
              <li>
                {strings.result.manifestFormatLabel}: <code>{report.format}</code>
              </li>
              <li>
                {strings.result.manifestTemplateVersionLabel}:{" "}
                <code>{report.template_version}</code>
              </li>
              <li>
                {strings.result.manifestHashLabel}: <code>{report.sha256_hex}</code>
              </li>
              <li>
                {strings.result.manifestCreatedAtLabel}:{" "}
                {new Date(report.created_at).toLocaleString("ar")}
              </li>
            </ul>
            <button type="button" onClick={close}>
              {strings.result.manifestCloseButton}
            </button>
          </div>
        </div>
      ) : null}
    </section>
  );
}
