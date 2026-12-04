/**
 * The side panel's top-level state machine (Analysis 6 §8.8). Every
 * `chrome.*`/network call is isolated to the small set of callbacks
 * below — `screens.tsx` never calls any of them directly, only receives
 * already-resolved data + a plain callback, which is what keeps the
 * screens themselves trivially testable.
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import type { JSX } from "react";

import type { DetectResult } from "../core/messages";
import { buildLensSubmissionBody, type LensSubmissionBody } from "../core/payload";
import { strings } from "../i18n/strings";
import { TibyanBackendClient } from "../lib/apiClient";
import {
  ConsentScreen,
  DetectionScreen,
  FailureScreen,
  IdleScreen,
  PreviewAckScreen,
  ProgressScreen,
  SettingsScreen,
  SummaryScreen,
} from "./screens";

type Screen =
  | { kind: "loading" }
  | { kind: "consent" }
  | { kind: "idle" }
  | { kind: "detecting" }
  | { kind: "detection"; detection: DetectResult }
  | { kind: "preview"; detection: DetectResult }
  | { kind: "progress"; auditId: string; status: string }
  | { kind: "summary"; verdictCounts: Record<string, number>; reportUrl: string }
  | { kind: "settings" }
  | { kind: "failure"; reason: string };

const API_BASE_URL: string =
  (import.meta.env.VITE_TIBYAN_API_BASE_URL as string | undefined) ?? "http://127.0.0.1:8000";
const WEB_APP_BASE_URL: string =
  (import.meta.env.VITE_TIBYAN_WEB_BASE_URL as string | undefined) ?? "http://127.0.0.1:5173";

/** Thin wrapper so tests can stub `chrome.runtime.sendMessage` without a
 * full chrome mock for every call site. */
async function sendToBackground<T>(message: unknown): Promise<T> {
  return new Promise((resolve, reject) => {
    chrome.runtime.sendMessage(message, (response: unknown) => {
      if (chrome.runtime.lastError) {
        reject(new Error(chrome.runtime.lastError.message));
        return;
      }
      resolve(response as T);
    });
  });
}

export function App(): JSX.Element {
  const [screen, setScreen] = useState<Screen>({ kind: "loading" });
  const [attachEvidence, setAttachEvidence] = useState(false);
  const api = useMemo(() => new TibyanBackendClient({ baseUrl: API_BASE_URL }), []);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      const accepted =
        typeof chrome !== "undefined" ? await chrome.storage.local.get("consentAccepted") : {};
      if (!cancelled) {
        setScreen(accepted.consentAccepted === true ? { kind: "idle" } : { kind: "consent" });
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const onAcceptConsent = useCallback(() => {
    void chrome.storage.local.set({ consentAccepted: true }).then(() => {
      setScreen({ kind: "idle" });
    });
  }, []);

  const onAnalyze = useCallback(() => {
    setScreen({ kind: "detecting" });
    void (async () => {
      try {
        const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
        if (!tab?.id) {
          setScreen({ kind: "failure", reason: "لا تبويب نشط حالياً." });
          return;
        }
        const result = await sendToBackground<DetectResult>({
          type: "DETECT_REQUEST",
          tabId: tab.id,
        });
        setScreen({ kind: "detection", detection: result });
      } catch (err) {
        setScreen({
          kind: "failure",
          reason: err instanceof Error ? err.message : "تعذّر تحليل هذه الصفحة.",
        });
      }
    })();
  }, []);

  const onStartFullAudit = useCallback((detection: DetectResult) => {
    setScreen({ kind: "preview", detection });
  }, []);

  const buildPreviewPayload = useCallback(
    (detection: DetectResult): LensSubmissionBody => {
      const policyUrl = detection.policyCandidates[0]?.href ?? null;
      return buildLensSubmissionBody({
        clientVersion: chrome.runtime.getManifest().version,
        origin: "", // filled from the active tab at send time (see onSend)
        policyUrl,
        observedDomains: attachEvidence ? detection.domainsSeen.map((d) => d.etld1) : [],
        consentAckVersion: "2025-1",
        clientFlags: { incognito: false, blockersDetected: false, truncated: detection.truncated },
      });
    },
    [attachEvidence],
  );

  const onSend = useCallback(
    (detection: DetectResult) => {
      void (async () => {
        try {
          const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
          const origin = tab?.url ? new URL(tab.url).origin : "";
          const result = await sendToBackground<{ auditId: string; status: string }>({
            type: "START_AUDIT",
            origin,
            policyUrl: detection.policyCandidates[0]?.href ?? null,
            attachEvidence,
            observedDomains: attachEvidence ? detection.domainsSeen.map((d) => d.etld1) : [],
          });
          setScreen({ kind: "progress", auditId: result.auditId, status: result.status });
        } catch (err) {
          setScreen({
            kind: "failure",
            reason: err instanceof Error ? err.message : "تعذّر بدء الفحص.",
          });
        }
      })();
    },
    [attachEvidence],
  );

  const onCancelPreview = useCallback(() => {
    setScreen({ kind: "idle" });
  }, []);

  const pollStatus = useCallback(
    (auditId: string) => {
      void (async () => {
        try {
          const status = await api.getAuditStatus(auditId);
          if (
            ["completed", "completed_with_limitations", "failed", "canceled"].includes(
              status.status,
            )
          ) {
            setScreen({
              kind: "summary",
              verdictCounts: status.verdict_counts,
              reportUrl: `${WEB_APP_BASE_URL}/#/audits/${auditId}`,
            });
          } else {
            setScreen({ kind: "progress", auditId, status: status.status });
          }
        } catch (err) {
          setScreen({
            kind: "failure",
            reason: err instanceof Error ? err.message : "تعذّر متابعة حالة الفحص.",
          });
        }
      })();
    },
    [api],
  );

  const onOpenSettings = useCallback(() => {
    setScreen({ kind: "settings" });
  }, []);

  const onClearLocalData = useCallback(() => {
    void chrome.storage.local.clear().then(() => {
      void chrome.storage.session.clear().then(() => {
        setScreen({ kind: "consent" });
      });
    });
  }, []);

  useEffect(() => {
    if (screen.kind !== "progress") {
      return;
    }
    const timer = setInterval(() => {
      pollStatus(screen.auditId);
    }, 2000);
    return () => {
      clearInterval(timer);
    };
  }, [screen, pollStatus]);

  if (screen.kind === "loading" || screen.kind === "detecting") {
    return <p role="status">جارٍ التحميل…</p>;
  }
  if (screen.kind === "consent") {
    return <ConsentScreen onAccept={onAcceptConsent} />;
  }
  if (screen.kind === "idle") {
    return (
      <>
        <IdleScreen onAnalyze={onAnalyze} />
        <button type="button" onClick={onOpenSettings}>
          {strings.settings.heading}
        </button>
      </>
    );
  }
  if (screen.kind === "settings") {
    return (
      <SettingsScreen
        version={chrome.runtime.getManifest().version}
        onClearLocalData={onClearLocalData}
      />
    );
  }
  if (screen.kind === "detection") {
    return (
      <DetectionScreen
        detection={screen.detection}
        onStartFullAudit={() => {
          onStartFullAudit(screen.detection);
        }}
      />
    );
  }
  if (screen.kind === "preview") {
    return (
      <PreviewAckScreen
        payload={buildPreviewPayload(screen.detection)}
        attachEvidence={attachEvidence}
        onToggleAttach={setAttachEvidence}
        onSend={() => {
          onSend(screen.detection);
        }}
        onCancel={onCancelPreview}
      />
    );
  }
  if (screen.kind === "progress") {
    return (
      <ProgressScreen
        status={screen.status}
        onCancel={() => {
          setScreen({ kind: "idle" });
        }}
      />
    );
  }
  if (screen.kind === "summary") {
    return <SummaryScreen verdictCounts={screen.verdictCounts} reportUrl={screen.reportUrl} />;
  }
  return (
    <FailureScreen
      reason={screen.reason}
      onRetry={() => {
        setScreen({ kind: "idle" });
      }}
    />
  );
}
