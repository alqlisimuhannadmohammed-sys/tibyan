import { strings } from "../i18n/strings";

export function AboutPage(): JSX.Element {
  const copy = strings.shell.about;
  return (
    <article className="info-page" aria-labelledby="about-heading">
      <header className="info-page-header">
        <span className="page-eyebrow">{strings.shell.nav.group}</span>
        <h1 id="about-heading">{copy.heading}</h1>
        <p>{copy.intro}</p>
        <div className="about-principles">
          <strong>{copy.tagline}</strong>
          <span>{copy.principle}</span>
        </div>
      </header>

      <section className="invariants-section" aria-labelledby="invariants-heading">
        <div className="section-heading">
          <div>
            <span className="section-kicker">{copy.rulesEyebrow}</span>
            <h2 id="invariants-heading">{copy.rulesHeading}</h2>
          </div>
        </div>
        <div className="invariants-grid">
          {copy.rules.map((rule) => (
            <article className="invariant-card" key={rule.code}>
              <span className="invariant-code">{rule.code}</span>
              <p>{rule.text}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="verdicts-section" aria-labelledby="about-verdicts-heading">
        <h2 id="about-verdicts-heading">{copy.verdictHeading}</h2>
        <ul className="about-verdict-list">
          {copy.verdicts.map((verdict, index) => (
            <li key={verdict}>
              <span className={`legend-symbol legend-${index + 1}`} aria-hidden="true" />
              {verdict}
            </li>
          ))}
        </ul>
      </section>

      <section className="implementation-note" aria-labelledby="implementation-heading">
        <h2 id="implementation-heading">{copy.statusHeading}</h2>
        <p>{copy.statusText}</p>
      </section>
    </article>
  );
}
