import { strings } from "../i18n/strings";

export function MethodologyPage(): JSX.Element {
  const copy = strings.shell.methodology;
  return (
    <article className="info-page" aria-labelledby="methodology-heading">
      <header className="info-page-header">
        <span className="page-eyebrow">{strings.shell.nav.group}</span>
        <h1 id="methodology-heading">{copy.heading}</h1>
        <p>{copy.intro}</p>
      </header>

      <section className="method-stages" aria-label={copy.heading}>
        {copy.stages.map((stage, index) => (
          <article className="method-stage" key={stage.title}>
            <div className="stage-marker" aria-hidden="true">
              {String(index + 1).padStart(2, "0")}
            </div>
            <div className="stage-content">
              <h2>{stage.title}</h2>
              <p>{stage.description}</p>
            </div>
          </article>
        ))}
      </section>

      <section className="method-boundaries" aria-labelledby="boundary-heading">
        <h2 id="boundary-heading">{copy.boundaryHeading}</h2>
        <ul>
          {copy.boundaries.map((boundary) => (
            <li key={boundary}>{boundary}</li>
          ))}
        </ul>
      </section>
    </article>
  );
}
