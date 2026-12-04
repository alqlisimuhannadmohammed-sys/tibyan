import type { ReactNode } from "react";
import { useState } from "react";
import { strings } from "../i18n/strings";
import { ThemeToggle } from "./ThemeToggle";

export type ShellSection =
  | "home"
  | "submit"
  | "status"
  | "result"
  | "list"
  | "demo"
  | "evidence"
  | "regulatory"
  | "methodology"
  | "about";

export type PrimaryNavTarget = "home" | "submit" | "list" | "methodology" | "about";
export type ReportNavTarget = "result" | "evidence" | "regulatory";

interface AppShellProps {
  section: ShellSection;
  onNavigate: (section: PrimaryNavTarget) => void;
  /**
   * When set, a real audit id is open on a report route (`result` /
   * `demo` / `evidence` / `regulatory`) — the conditional report sub-menu
   * is keyed off this real route param, never off invented data.
   */
  reportAuditId?: string | undefined;
  onNavigateReport?: ((target: ReportNavTarget) => void) | undefined;
  /** Real audit count for "سجل الفحوصات", when cheaply available (e.g.
   * already loaded in this session). Omitted — not faked — otherwise. */
  auditsCount?: number | undefined;
  children: ReactNode;
}

const titles: Record<ShellSection, string> = {
  home: strings.shell.pages.home,
  submit: strings.shell.pages.submit,
  status: strings.shell.pages.status,
  result: strings.shell.pages.result,
  list: strings.shell.pages.list,
  demo: strings.shell.pages.demo,
  evidence: strings.shell.pages.evidence,
  regulatory: strings.shell.pages.regulatory,
  methodology: strings.shell.pages.methodology,
  about: strings.shell.pages.about,
};

export function AppShell({
  section,
  onNavigate,
  reportAuditId,
  onNavigateReport,
  auditsCount,
  children,
}: AppShellProps): JSX.Element {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  function navigate(target: PrimaryNavTarget): void {
    setMobileMenuOpen(false);
    onNavigate(target);
  }

  function navigateReport(target: ReportNavTarget): void {
    setMobileMenuOpen(false);
    onNavigateReport?.(target);
  }

  const primaryNavItems: Array<{
    id: PrimaryNavTarget;
    label: string;
    symbol: string;
    count?: number | undefined;
  }> = [
    // Task 3 — "الرئيسية" now points at the real Home page/route instead
    // of the "submit" placeholder task 2 used.
    { id: "home", label: strings.shell.nav.home, symbol: "⌂" },
    { id: "submit", label: strings.shell.nav.newScan, symbol: "＋" },
    { id: "list", label: strings.shell.nav.history, symbol: "≡", count: auditsCount },
    { id: "methodology", label: strings.shell.nav.methodology, symbol: "⌁" },
    { id: "about", label: strings.shell.nav.about, symbol: "◇" },
  ];

  const reportNavItems: Array<{ id: ReportNavTarget; label: string; symbol: string }> = [
    { id: "result", label: strings.shell.nav.reportSummary, symbol: "▤" },
    // Task 4 (evidence explorer) replaces this placeholder's target page;
    // the nav link and route (`#/evidence/:auditId`) already work today.
    { id: "evidence", label: strings.shell.nav.evidenceDetails, symbol: "⌕" },
    // Task 5 (regulatory relevance) replaces this placeholder's target
    // page; the nav link and route (`#/regulatory/:auditId`) already
    // work today.
    { id: "regulatory", label: strings.shell.nav.regulatoryRelevance, symbol: "⚖" },
  ];

  const sidebarNav = (
    <>
      <div className="sidebar-caption">{strings.shell.navigationLabel}</div>
      <nav className="sidebar-nav" aria-label={strings.shell.navigationLabel}>
        <ul className="nav-list">
          {primaryNavItems.map((item, index) => {
            const isActive = section === item.id || (item.id === "submit" && section === "submit");
            return (
              <li key={`${item.id}-${index}`}>
                <button
                  type="button"
                  className={isActive ? "nav-item active" : "nav-item"}
                  aria-current={isActive ? "page" : undefined}
                  onClick={() => navigate(item.id)}
                >
                  <span className="nav-symbol" aria-hidden="true">
                    {item.symbol}
                  </span>
                  <span className="nav-label">{item.label}</span>
                  {item.count !== undefined ? (
                    <span className="nav-count">{item.count}</span>
                  ) : null}
                </button>
              </li>
            );
          })}
        </ul>
      </nav>

      {reportAuditId ? (
        <div className="report-submenu">
          <div className="sidebar-caption sidebar-caption-secondary">
            {strings.shell.nav.reportGroup}
          </div>
          <nav className="sidebar-nav report-nav" aria-label={strings.shell.nav.reportGroup}>
            <ul className="nav-list">
              {reportNavItems.map((item) => {
                const isActive = section === item.id;
                return (
                  <li key={item.id}>
                    <button
                      type="button"
                      className={isActive ? "nav-item nav-item-sub active" : "nav-item nav-item-sub"}
                      aria-current={isActive ? "page" : undefined}
                      onClick={() => navigateReport(item.id)}
                    >
                      <span className="nav-symbol" aria-hidden="true">
                        {item.symbol}
                      </span>
                      <span className="nav-label">{item.label}</span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </nav>
        </div>
      ) : null}
    </>
  );

  return (
    <div className="app-shell">
      <a href="#main-content" className="visually-hidden skip-link">
        {strings.shell.skip}
      </a>

      <header className="mobile-topbar">
        <button className="brand brand-compact" type="button" onClick={() => navigate("home")}>
          <span className="brand-mark" aria-hidden="true">
            ت
          </span>
          <span className="brand-copy">
            <strong>{strings.appName}</strong>
            <span>{strings.shell.brandSubtitle}</span>
          </span>
        </button>
        <button
          type="button"
          className="mobile-menu-toggle"
          aria-label={mobileMenuOpen ? strings.shell.mobileMenuClose : strings.shell.mobileMenuOpen}
          aria-expanded={mobileMenuOpen}
          aria-controls="mobile-sidebar-drawer"
          onClick={() => setMobileMenuOpen((open) => !open)}
        >
          <span aria-hidden="true">{mobileMenuOpen ? "✕" : "☰"}</span>
        </button>
      </header>

      {mobileMenuOpen ? (
        <div
          className="mobile-drawer-overlay"
          onClick={() => setMobileMenuOpen(false)}
          aria-hidden="true"
        />
      ) : null}

      <aside
        id="mobile-sidebar-drawer"
        className={mobileMenuOpen ? "sidebar sidebar-drawer-open" : "sidebar"}
        aria-label={strings.shell.sidebarLabel}
      >
        <button className="brand" type="button" onClick={() => navigate("home")}>
          <span className="brand-mark" aria-hidden="true">
            ت
          </span>
          <span className="brand-copy">
            <strong>{strings.appName}</strong>
            <span>{strings.shell.brandSubtitle}</span>
          </span>
        </button>

        {sidebarNav}

        <div className="sidebar-note">
          <span className="note-icon" aria-hidden="true">
            i
          </span>
          <p>{strings.shell.sidebarNote}</p>
        </div>
        <div className="sidebar-footer">
          <span className="footer-dot" aria-hidden="true" />
          <span>{strings.shell.footerStatus}</span>
        </div>
        <ThemeToggle />
      </aside>

      <div className="workspace">
        <header className="topbar">
          <div className="breadcrumb">
            <span>{strings.appName}</span>
            <span aria-hidden="true">/</span>
            <strong>{titles[section]}</strong>
          </div>
          <div className="topbar-actions">
            <span className="privacy-chip">
              <span aria-hidden="true">◆</span>
              {strings.shell.privacyChip}
            </span>
            {section !== "submit" ? (
              <button type="button" className="topbar-button" onClick={() => navigate("submit")}>
                {strings.shell.newAudit}
              </button>
            ) : null}
          </div>
        </header>
        <main id="main-content" className="page-content">
          {children}
        </main>
        <footer className="page-footer">{strings.shell.footer}</footer>
      </div>
    </div>
  );
}
