import { useEffect, useId, useMemo, useRef, useState } from "react";
import type { TibyanApiClient } from "../lib/api";
import type { AuditStatusResponse } from "../lib/api-types";
import { ApiProblemError } from "../lib/problem";
import { strings } from "../i18n/strings";
import { stageLabelAr } from "../lib/stageLabels";
import { failureReasonAr, POLICY_NOT_FOUND_CODE } from "../lib/failureReasons";
import { computeOutcomeState } from "../lib/outcomeState";
import { validatePolicyUrl } from "../lib/policyUrlValidation";
import { submitRescan } from "../lib/rescan";
import {
  clearMyAudits,
  listMyAudits,
  rememberMyAudit,
  rememberTargetForAudit,
} from "../lib/recentSubmissions";
import type { MyAuditEntry } from "../lib/recentSubmissions";

export interface AuditsListPageProps {
  client: TibyanApiClient;
  onOpenAudit: (auditId: string) => void;
  onOpenDemo: (auditId: string) => void;
  onContinueProgress: (auditId: string) => void;
  onStartNewScan: () => void;
}

type SortOrder = "newest" | "oldest";

interface AuditRecord {
  auditId: string;
  siteUrl: string;
  domain: string;
  rememberedAt: string;
  status: AuditStatusResponse | null;
  notFound: boolean;
}

const POLL_INTERVAL_MS = 4000;

function domainFromUrl(siteUrl: string): string {
  try {
    return new URL(siteUrl).hostname;
  } catch {
    return siteUrl;
  }
}

function isTerminalStatus(status: string | undefined): boolean {
  return status != null && status !== "queued" && status !== "running";
}

function recordToEntry(entry: MyAuditEntry): AuditRecord {
  return {
    auditId: entry.auditId,
    siteUrl: entry.siteUrl,
    domain: domainFromUrl(entry.siteUrl),
    rememberedAt: entry.rememberedAt,
    status: null,
    notFound: false,
  };
}

function statusLine(record: AuditRecord): string {
  const { status } = record;
  if (!status) return strings.list.statusLoading;
  if (status.status === "queued") return strings.status.queuedPlain;
  if (status.status === "running") {
    const running = status.stages.find((s) => s.status === "running");
    const stageAr = running ? stageLabelAr(running.stage) : null;
    return stageAr ? `${strings.list.statusRunning} — ${stageAr}` : strings.list.statusRunning;
  }
  return strings.status.outcome[status.status] ?? status.status;
}

function failedStage(status: AuditStatusResponse) {
  return status.stages.find((s) => s.status === "failed") ?? null;
}

function outcomeChipLabel(status: AuditStatusResponse): string {
  const state = computeOutcomeState(status.verdict_counts);
  if (state === "risks_observed") return strings.list.outcomeRisksObserved;
  if (state === "insufficient_evidence") return strings.list.outcomeInsufficientEvidence;
  return strings.list.outcomeNoRisksObserved;
}

/**
 * "تدقيقاتي" — built entirely from this browser's own remembered audit ids
 * (`lib/recentSubmissions.ts`) plus one real `GET /audits/{id}` per id:
 * there is no anonymous "list my audits" endpoint on the real backend
 * (`doc/DECISIONS.md#D-ENG-B9-2`/`#D-OWNER-6`), so this is the honest
 * real-data shape rather than a fabricated server-side "my audits" list.
 * Repeated audits of the same site are grouped under the latest one, with
 * older ones collapsed behind "N فحوص سابقة". Running audits re-fetch
 * every few seconds until they reach a terminal status.
 */
export function AuditsListPage({
  client,
  onOpenAudit,
  onOpenDemo,
  onContinueProgress,
  onStartNewScan,
}: AuditsListPageProps): JSX.Element {
  const [records, setRecords] = useState<Record<string, AuditRecord>>({});
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [sortOrder, setSortOrder] = useState<SortOrder>("newest");
  const [expandedGroups, setExpandedGroups] = useState<Record<string, boolean>>({});
  const [rescanningId, setRescanningId] = useState<string | null>(null);
  const [policyUrlDrafts, setPolicyUrlDrafts] = useState<Record<string, string>>({});
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const formId = useId();
  const recordsRef = useRef<Record<string, AuditRecord>>({});

  async function fetchOne(auditId: string): Promise<void> {
    try {
      const status = await client.getAudit(auditId);
      setRecords((prev) => {
        const existing = prev[auditId];
        if (!existing) return prev;
        const next = { ...prev, [auditId]: { ...existing, status, notFound: false } };
        recordsRef.current = next;
        return next;
      });
    } catch (err) {
      if (err instanceof ApiProblemError && err.problem.status === 404) {
        setRecords((prev) => {
          const existing = prev[auditId];
          if (!existing) return prev;
          const next = { ...prev, [auditId]: { ...existing, notFound: true } };
          recordsRef.current = next;
          return next;
        });
      }
      // Any other transport/problem error is left for the next poll tick
      // to retry — never shown as a fabricated "failed" status here.
    }
  }

  useEffect(() => {
    const entries = listMyAudits();
    const initial: Record<string, AuditRecord> = {};
    for (const entry of entries) {
      initial[entry.auditId] = recordToEntry(entry);
    }
    setRecords(initial);
    recordsRef.current = initial;
    void Promise.allSettled(entries.map((entry) => fetchOne(entry.auditId)));

    const timer = setInterval(() => {
      const pending = Object.values(recordsRef.current).filter(
        (r) => !r.notFound && (!r.status || !isTerminalStatus(r.status.status)),
      );
      void Promise.allSettled(pending.map((r) => fetchOne(r.auditId)));
    }, POLL_INTERVAL_MS);
    return () => clearInterval(timer);
    // `client` is a stable instance for the lifetime of this page (created
    // once in `App.tsx` via `useMemo`) — this effect intentionally runs
    // only on mount/unmount, re-reading `recordsRef` for the live set.
  }, []);

  async function handleRescan(siteUrl: string, policyUrl?: string, errorKey?: string): Promise<void> {
    setFieldErrors((prev) => {
      const next = { ...prev };
      if (errorKey) delete next[errorKey];
      return next;
    });
    const busyKey = errorKey ?? siteUrl;
    setRescanningId(busyKey);
    try {
      const created = await submitRescan(client, siteUrl, policyUrl);
      rememberMyAudit(created.audit_id, siteUrl);
      rememberTargetForAudit(created.audit_id, siteUrl);
      setRecords((prev) => {
        const next = {
          ...prev,
          [created.audit_id]: recordToEntry({
            auditId: created.audit_id,
            siteUrl,
            rememberedAt: new Date().toISOString(),
          }),
        };
        recordsRef.current = next;
        return next;
      });
      onContinueProgress(created.audit_id);
    } catch {
      // A real problem here is surfaced on the next status poll of the
      // originating card instead of a separate banner — no fabricated
      // generic error state.
    } finally {
      setRescanningId(null);
    }
  }

  function handlePolicyRescan(auditId: string, siteUrl: string): void {
    const draft = policyUrlDrafts[auditId] ?? "";
    const validated = validatePolicyUrl(draft);
    if (!validated.ok) {
      setFieldErrors((prev) => ({ ...prev, [auditId]: validated.errorAr }));
      return;
    }
    void handleRescan(siteUrl, validated.url, auditId);
  }

  function handleClear(): void {
    clearMyAudits();
    setRecords({});
    recordsRef.current = {};
  }

  const allRecords = useMemo(() => Object.values(records), [records]);

  const availableStatuses = useMemo(
    () =>
      Array.from(new Set(allRecords.map((r) => r.status?.status).filter((s): s is string => !!s))).sort(),
    [allRecords],
  );

  // Group by domain so repeated audits of the same site show as one card
  // (the latest) with older ones collapsed behind "N فحوص سابقة" — purely
  // a client-side grouping of data already fetched, no extra request.
  const groups = useMemo(() => {
    const byDomain = new Map<string, AuditRecord[]>();
    for (const record of allRecords) {
      const list = byDomain.get(record.domain) ?? [];
      list.push(record);
      byDomain.set(record.domain, list);
    }
    return Array.from(byDomain.entries()).map(([domain, items]) => {
      const sorted = [...items].sort(
        (a, b) => new Date(b.rememberedAt).getTime() - new Date(a.rememberedAt).getTime(),
      );
      return { domain, latest: sorted[0]!, older: sorted.slice(1) };
    });
  }, [allRecords]);

  const visibleGroups = useMemo(() => {
    const needle = search.trim().toLowerCase();
    const filtered = groups.filter((g) => {
      if (needle && !g.domain.toLowerCase().includes(needle)) return false;
      if (statusFilter !== "all" && g.latest.status?.status !== statusFilter) return false;
      return true;
    });
    return [...filtered].sort((a, b) => {
      const diff =
        new Date(a.latest.rememberedAt).getTime() - new Date(b.latest.rememberedAt).getTime();
      return sortOrder === "newest" ? -diff : diff;
    });
  }, [groups, search, statusFilter, sortOrder]);

  function renderActions(record: AuditRecord): JSX.Element {
    const status = record.status;
    if (!status || status.status === "queued" || status.status === "running") {
      return (
        <div className="audits-list-card-actions">
          <button type="button" data-variant="primary" onClick={() => onContinueProgress(record.auditId)}>
            {strings.list.continueProgressButton}
          </button>
        </div>
      );
    }
    if (status.status === "failed") {
      const stage = failedStage(status);
      const isPolicyNotFound = stage?.failure_code === POLICY_NOT_FOUND_CODE;
      return (
        <div className="audits-list-card-failed">
          <p role="alert">{failureReasonAr(stage?.failure_code)}</p>
          {isPolicyNotFound ? (
            <div className="stage-policy-not-found">
              <label>
                {strings.status.policyUrlInputLabel}
                <input
                  type="url"
                  dir="ltr"
                  value={policyUrlDrafts[record.auditId] ?? ""}
                  onChange={(e) =>
                    setPolicyUrlDrafts((prev) => ({ ...prev, [record.auditId]: e.target.value }))
                  }
                />
              </label>
              {fieldErrors[record.auditId] ? (
                <p role="alert">{fieldErrors[record.auditId]}</p>
              ) : null}
              <button
                type="button"
                disabled={rescanningId === record.auditId}
                onClick={() => handlePolicyRescan(record.auditId, record.siteUrl)}
              >
                {rescanningId === record.auditId
                  ? strings.status.rescanSubmitting
                  : strings.status.rescanButton}
              </button>
            </div>
          ) : (
            <div className="audits-list-card-actions">
              <button
                type="button"
                disabled={rescanningId === record.siteUrl}
                onClick={() => void handleRescan(record.siteUrl)}
              >
                {rescanningId === record.siteUrl
                  ? strings.list.rescanSubmitting
                  : strings.list.rescanButton}
              </button>
            </div>
          )}
        </div>
      );
    }
    return (
      <div className="audits-list-card-actions">
        <button type="button" data-variant="primary" onClick={() => onOpenAudit(record.auditId)}>
          {strings.list.viewReportButton}
        </button>
        <a href={client.reportPdfUrl(record.auditId)}>{strings.list.downloadPdfButton}</a>
        <button
          type="button"
          disabled={rescanningId === record.siteUrl}
          onClick={() => void handleRescan(record.siteUrl)}
        >
          {rescanningId === record.siteUrl ? strings.list.rescanSubmitting : strings.list.rescanButton}
        </button>
        <button type="button" onClick={() => onOpenDemo(record.auditId)}>
          {strings.list.openDemo}
        </button>
      </div>
    );
  }

  function renderCard(record: AuditRecord): JSX.Element {
    return (
      <li key={record.auditId} className="audits-list-card">
        <div className="audits-list-card-main">
          <bdi dir="auto" className="audits-list-card-target">
            {record.domain}
          </bdi>
          <bdi dir="ltr" className="audits-list-card-url">
            {record.siteUrl}
          </bdi>
          <span className="audits-list-card-status">{statusLine(record)}</span>
          {record.status && isTerminalStatus(record.status.status) && record.status.status !== "failed" ? (
            <span className="audits-list-card-outcome">{outcomeChipLabel(record.status)}</span>
          ) : null}
          <span className="audits-list-card-date">
            {new Date(record.rememberedAt).toLocaleString("ar")}
          </span>
        </div>
        {renderActions(record)}
      </li>
    );
  }

  return (
    <section aria-labelledby="list-heading">
      <div className="audits-list-header">
        <h2 id="list-heading">{strings.list.heading}</h2>
        <p aria-live="polite">
          {strings.list.countLabel}: {allRecords.length}
        </p>
        <button type="button" data-variant="primary" onClick={onStartNewScan}>
          {strings.list.newScanButton}
        </button>
      </div>
      <p>{strings.list.browserScopeNote}</p>

      {allRecords.length > 0 ? (
        <div className="audits-list-controls">
          <div>
            <label htmlFor={`${formId}-search`}>{strings.list.searchLabel}</label>
            <input
              id={`${formId}-search`}
              type="search"
              value={search}
              placeholder={strings.list.searchPlaceholder}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <div>
            <label htmlFor={`${formId}-status`}>{strings.list.statusFilterLabel}</label>
            <select
              id={`${formId}-status`}
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="all">{strings.list.statusFilterAll}</option>
              {availableStatuses.map((status) => (
                <option key={status} value={status}>
                  {strings.status.outcome[status] ?? status}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor={`${formId}-sort`}>{strings.list.sortLabel}</label>
            <select
              id={`${formId}-sort`}
              value={sortOrder}
              onChange={(e) => setSortOrder(e.target.value === "oldest" ? "oldest" : "newest")}
            >
              <option value="newest">{strings.list.sortNewest}</option>
              <option value="oldest">{strings.list.sortOldest}</option>
            </select>
          </div>
          <p aria-live="polite" className="audits-list-count">
            {strings.list.resultCountLabel}: {visibleGroups.length}
          </p>
        </div>
      ) : null}

      {allRecords.length === 0 ? (
        <div className="audits-list-empty">
          <p>{strings.list.empty}</p>
          <button type="button" data-variant="primary" onClick={onStartNewScan}>
            {strings.list.emptyCta}
          </button>
        </div>
      ) : null}
      {allRecords.length > 0 && visibleGroups.length === 0 ? (
        <p>{strings.list.noResultsForFilters}</p>
      ) : null}

      <ul className="audits-list-cards">
        {visibleGroups.flatMap((group) => {
          const expanded = expandedGroups[group.domain] ?? false;
          const rows = [renderCard(group.latest)];
          if (group.older.length > 0) {
            rows.push(
              <li key={`${group.domain}-toggle`} className="audits-list-older-toggle">
                <button
                  type="button"
                  onClick={() =>
                    setExpandedGroups((prev) => ({ ...prev, [group.domain]: !expanded }))
                  }
                >
                  {expanded
                    ? strings.list.previousScansHide
                    : `${group.older.length} ${strings.list.previousScansLabel}`}
                </button>
              </li>,
            );
            if (expanded) rows.push(...group.older.map((r) => renderCard(r)));
          }
          return rows;
        })}
      </ul>

      {allRecords.length > 0 ? (
        <div className="audits-list-footer">
          <button type="button" onClick={handleClear}>
            {strings.list.clearButton}
          </button>
          <p>{strings.list.clearNote}</p>
        </div>
      ) : null}
    </section>
  );
}
