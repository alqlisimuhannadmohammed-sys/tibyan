import { useMemo } from "react";
import { TibyanApiClient } from "./lib/api";
import { useRoute } from "./router";
import { SubmitPage } from "./pages/SubmitPage";
import { StatusPage } from "./pages/StatusPage";
import { ResultPage } from "./pages/ResultPage";
import { EvidencePage } from "./pages/EvidencePage";
import { RegulatoryPage } from "./pages/RegulatoryPage";
import { AuditsListPage } from "./pages/AuditsListPage";
import { DemoPage } from "./pages/DemoPage";
import { strings } from "./i18n/strings";
import { AppShell } from "./components/AppShell";
import { MethodologyPage } from "./pages/MethodologyPage";
import { AboutPage } from "./pages/AboutPage";
import { HomePage } from "./pages/HomePage";

export interface AppProps {
  /** Overrides the API origin — empty string (default) means same-origin,
   * used in production. Tests pass the real backend harness's port here
   * (`doc/DECISIONS.md#D-ENG-B10-*`). */
  apiBaseUrl?: string;
}

/**
 * The B10 shell: a skip link, a two-item nav (submit / my audits), and
 * the four real screens wired to B9's real API. `dir="rtl"`/`lang="ar"`
 * are already set on `<html>` (`index.html`, carried over from B1) — this
 * component adds no competing direction override anywhere.
 */
export function App({ apiBaseUrl = "" }: AppProps): JSX.Element {
  const [route, navigate] = useRoute();
  const client = useMemo(() => new TibyanApiClient({ baseUrl: apiBaseUrl }), [apiBaseUrl]);

  const section = route.name;
  const reportAuditId =
    route.name === "result" ||
    route.name === "demo" ||
    route.name === "evidence" ||
    route.name === "regulatory"
      ? route.auditId
      : undefined;
  return (
    <AppShell
      section={section}
      onNavigate={(target) => {
        if (target === "home") navigate({ name: "home" });
        else if (target === "submit") navigate({ name: "submit" });
        else if (target === "list") navigate({ name: "list" });
        else if (target === "methodology") navigate({ name: "methodology" });
        else navigate({ name: "about" });
      }}
      reportAuditId={reportAuditId}
      onNavigateReport={(target) => {
        if (!reportAuditId) return;
        navigate({ name: target, auditId: reportAuditId });
      }}
    >
      {route.name === "home" ? (
        <HomePage
          onStartScan={() => navigate({ name: "submit" })}
          onNavigateMethodology={() => navigate({ name: "methodology" })}
        />
      ) : null}
      {route.name === "submit" ? (
        <>
          <section className="hero-panel" aria-labelledby="home-title">
            <div className="hero-copy">
              <span className="eyebrow">
                <span aria-hidden="true">◈</span>
                {strings.shell.home.eyebrow}
              </span>
              <h1 id="home-title">
                {strings.shell.home.title}
                <br />
                <span>{strings.shell.home.titleAccent}</span>
              </h1>
              <p>{strings.shell.home.description}</p>
              <div className="principle-callout">
                <span aria-hidden="true">“</span>
                <strong>{strings.shell.home.principle}</strong>
              </div>
            </div>
            <div className="hero-visual" aria-hidden="true">
              <div className="visual-orbit orbit-one" />
              <div className="visual-orbit orbit-two" />
              <div className="visual-card visual-card-main">
                <span className="visual-mark">ت</span>
                <span className="visual-line long" />
                <span className="visual-line" />
                <span className="visual-line short" />
              </div>
              <div className="visual-card visual-card-evidence">
                <span className="visual-evidence-dot" />
                <span className="visual-line" />
                <span className="visual-line short" />
              </div>
            </div>
          </section>
          <div className="home-grid">
            <div className="home-form-column">
              <div className="section-heading">
                <div>
                  <span className="section-kicker">01</span>
                  <h2>{strings.submit.heading}</h2>
                </div>
                <span className="section-hint">{strings.shell.home.principle}</span>
              </div>
              <div className="content-card">
                <div className="scan-info-blocks">
                  <div className="scan-info-block">
                    <h3>{strings.shell.home.whatItChecksHeading}</h3>
                    <p>{strings.shell.home.whatItChecksBody}</p>
                  </div>
                  <div className="scan-info-block">
                    <h3>{strings.shell.home.scopeNoticeHeading}</h3>
                    <p>{strings.shell.home.scopeNoticeBody}</p>
                  </div>
                </div>
                <SubmitPage
                  client={client}
                  onCreated={(auditId) => navigate({ name: "status", auditId })}
                />
              </div>
            </div>
            <aside className="home-aside">
              <section className="info-card">
                <span className="section-kicker">02</span>
                <h2>{strings.shell.home.scopeHeading}</h2>
                <ul className="scope-list">
                  <li>{strings.shell.home.scopePolicy}</li>
                  <li>{strings.shell.home.scopeBrowser}</li>
                  <li>{strings.shell.home.scopeLimits}</li>
                </ul>
              </section>
              <section className="info-card verdict-legend">
                <span className="section-kicker">03</span>
                <h2>{strings.shell.home.verdictHeading}</h2>
                <ul>
                  {strings.shell.home.verdicts.map((label, index) => (
                    <li key={label}>
                      <span className={`legend-symbol legend-${index + 1}`} aria-hidden="true" />
                      {label}
                    </li>
                  ))}
                </ul>
              </section>
            </aside>
          </div>
        </>
      ) : null}
      {route.name === "status" ? (
        <StatusPage
          client={client}
          auditId={route.auditId}
          onViewReport={(auditId) => navigate({ name: "result", auditId })}
          onRetry={() => navigate({ name: "submit" })}
          onRescanCreated={(auditId) => navigate({ name: "status", auditId })}
        />
      ) : null}
      {route.name === "result" ? (
        <ResultPage
          client={client}
          auditId={route.auditId}
          onRedirectToStatus={(auditId) => navigate({ name: "status", auditId })}
        />
      ) : null}
      {route.name === "demo" ? <DemoPage client={client} auditId={route.auditId} /> : null}
      {route.name === "evidence" ? <EvidencePage client={client} auditId={route.auditId} /> : null}
      {route.name === "regulatory" ? (
        <RegulatoryPage client={client} auditId={route.auditId} />
      ) : null}
      {route.name === "list" ? (
        <AuditsListPage
          client={client}
          onOpenAudit={(auditId) => navigate({ name: "result", auditId })}
          onOpenDemo={(auditId) => navigate({ name: "demo", auditId })}
          onContinueProgress={(auditId) => navigate({ name: "status", auditId })}
          onStartNewScan={() => navigate({ name: "submit" })}
        />
      ) : null}
      {route.name === "methodology" ? <MethodologyPage /> : null}
      {route.name === "about" ? <AboutPage /> : null}
    </AppShell>
  );
}
