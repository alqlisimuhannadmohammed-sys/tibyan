import { strings } from "../i18n/strings";
import { presentVerdict } from "../lib/verdictPresentation";
import type { VerdictKind } from "@tibyan/schemas";

export interface HomePageProps {
  onStartScan: () => void;
  onNavigateMethodology: () => void;
}

/**
 * Task 3 — the real "الرئيسية" (home) landing page. Previously this nav
 * item pointed at the `submit` route as a placeholder (task 2); this page
 * is the real target, repointed in `AppShell.tsx`/`App.tsx`.
 *
 * No animation is used anywhere in this page (not even a CSS transition),
 * so there is nothing for `prefers-reduced-motion` to need disabling —
 * the simplest way to honor it correctly.
 */

// Same order as `VERDICT_KIND_VALUES` (`@tibyan/schemas`) and as
// `strings.shell.about.verdicts` — never re-ordered independently.
const VERDICT_ORDER: readonly VerdictKind[] = [
  "direct_contradiction",
  "potential_inconsistency",
  "missing_disclosure",
  "ambiguous_disclosure",
  "consistent",
  "insufficient_evidence",
];

/**
 * Two real, completed live-mode audits against the project's own `.lab`
 * fixture hosts (`doc/phases/TRY-IT-evidence/`, TRY-IT phase). The local
 * dev API (`:8000`) was reachable (`/healthz` → `{"status":"ok"}`) while
 * this page was built, but `GET /api/v1/audits` (the only audit-id-
 * bearing list endpoint) requires an owner-scoped bearer token this
 * session has no documented value for, and no other evidence file under
 * `doc/phases/` records the two audits' real UUIDs in plain text — so
 * these cards cite each audit by its real, independently-verifiable
 * report manifest hash and issuance time instead of inventing or omitting
 * an identifier (read directly off the saved report PDFs/screenshots).
 */
interface RecordedOutput {
  scenarioLabel: string;
  host: string;
  verdictKinds: readonly VerdictKind[];
  verdictLabels: readonly string[];
  manifestSha256: string;
  issuedAt: string;
}

const RECORDED_OUTPUTS: readonly RecordedOutput[] = [
  {
    scenarioLabel: "سيناريو أ — طرف أول فقط",
    host: "s1_honors_reject.lab",
    verdictKinds: ["insufficient_evidence"],
    verdictLabels: ["أدلة غير كافية"],
    manifestSha256: "00a1babe7e52fc90418dfcdd060ecea1cb99adc567cd3668d2e581b25d102d6a",
    issuedAt: "2026-11-29 07:06:19",
  },
  {
    scenarioLabel: "سيناريو ب — تناقض موثَّق مع طرف ثالث",
    host: "s2_id_before_consent.lab",
    verdictKinds: ["missing_disclosure", "insufficient_evidence"],
    verdictLabels: ["إفصاح غائب", "أدلة غير كافية"],
    manifestSha256: "5a060635a284f15778a56a28e80063c55642f30da9d699be9e53795958eb891e",
    issuedAt: "2026-11-29 07:06:56",
  },
];

export function HomePage({ onStartScan, onNavigateMethodology }: HomePageProps): JSX.Element {
  const copy = strings.homePage;
  const verdictLabels = strings.shell.about.verdicts;

  return (
    <div className="home-landing">
      <section className="hero-panel" aria-labelledby="home-landing-title">
        <div className="hero-copy">
          <span className="eyebrow">
            <span aria-hidden="true">◈</span>
            {copy.eyebrow}
          </span>
          <h1 id="home-landing-title">{copy.heading}</h1>
          <p>{copy.description}</p>
          <div className="principle-callout">
            <span aria-hidden="true">“</span>
            <strong>{copy.principle}</strong>
          </div>
          <button type="button" className="topbar-button home-cta" onClick={onStartScan}>
            {copy.ctaStartScan}
          </button>
        </div>
      </section>

      <section className="info-card" aria-labelledby="home-how-it-works-heading">
        <div className="section-heading">
          <div>
            <span className="section-kicker">01</span>
            <h2 id="home-how-it-works-heading">{copy.howItWorksHeading}</h2>
          </div>
          <span className="section-hint">{copy.howItWorksIntro}</span>
        </div>
        <ol className="method-stages home-stage-teaser">
          {strings.shell.methodology.stages.map((stage, index) => (
            <li className="method-stage" key={stage.title}>
              <div className="stage-marker" aria-hidden="true">
                {String(index + 1).padStart(2, "0")}
              </div>
              <div className="stage-content">
                <h3>{stage.title}</h3>
              </div>
            </li>
          ))}
        </ol>
        <button type="button" className="home-read-more" onClick={onNavigateMethodology}>
          {copy.howItWorksReadMore}
          <span aria-hidden="true"> ←</span>
        </button>
      </section>

      <section className="info-card" aria-labelledby="home-verdicts-heading">
        <div className="section-heading">
          <div>
            <span className="section-kicker">02</span>
            <h2 id="home-verdicts-heading">{copy.verdictsHeading}</h2>
          </div>
          <span className="section-hint">{copy.verdictsIntro}</span>
        </div>
        <ul className="invariants-grid home-verdict-grid">
          {VERDICT_ORDER.map((kind, index) => {
            const presentation = presentVerdict(kind);
            return (
              <li className="invariant-card" key={kind}>
                <span className={presentation.badgeClassName}>{verdictLabels[index]}</span>
                <p>{copy.verdictDescriptions[index]}</p>
              </li>
            );
          })}
        </ul>
      </section>

      <section className="info-card" aria-labelledby="home-trust-heading">
        <div className="section-heading">
          <div>
            <span className="section-kicker">03</span>
            <h2 id="home-trust-heading">{copy.trustHeading}</h2>
          </div>
        </div>
        <ul className="scope-list home-trust-list">
          {copy.trustPrinciples.map((principle) => (
            <li key={principle}>{principle}</li>
          ))}
        </ul>
      </section>

      <section className="info-card" aria-labelledby="home-recorded-outputs-heading">
        <div className="section-heading">
          <div>
            <span className="section-kicker">04</span>
            <h2 id="home-recorded-outputs-heading">{copy.recordedOutputsHeading}</h2>
          </div>
          <span className="section-hint">{copy.recordedOutputsIntro}</span>
        </div>
        <ul className="recorded-output-grid">
          {RECORDED_OUTPUTS.map((output) => (
            <li className="recorded-output-card" key={output.manifestSha256}>
              <span className="recorded-output-badge">{copy.recordedOutputsBadge}</span>
              <h3>{output.scenarioLabel}</h3>
              <dl>
                <dt>{copy.recordedOutputsHostLabel}</dt>
                <dd>
                  <code>{output.host}</code>
                </dd>
                <dt>{copy.recordedOutputsVerdictLabel}</dt>
                <dd>
                  {output.verdictKinds.map((kind, i) => (
                    <span
                      key={kind}
                      className={presentVerdict(kind).badgeClassName}
                      style={{ marginInlineEnd: i === output.verdictKinds.length - 1 ? 0 : "0.4em" }}
                    >
                      {output.verdictLabels[i]}
                    </span>
                  ))}
                </dd>
                <dt>{copy.recordedOutputsDateLabel}</dt>
                <dd>{output.issuedAt}</dd>
                <dt>{copy.recordedOutputsHashLabel}</dt>
                <dd>
                  <code>{output.manifestSha256.slice(0, 16)}…</code>
                </dd>
              </dl>
            </li>
          ))}
        </ul>
        <p className="recorded-output-source-note">{copy.recordedOutputsSourceNote}</p>
      </section>
    </div>
  );
}
