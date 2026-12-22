import { go } from '../hooks'
import { DEMO_SCENARIOS, queueScenario } from '../sender/demoScenarios'

/** Six ready-made stories: pick one, and the send form is filled in for you. */
export function TryPage() {
  const start = (id: string) => {
    queueScenario(id)
    go('/send')
  }
  return (
    <div className="stack">
      <section className="card">
        <h1>Try a scenario</h1>
        <p className="lead">
          Six short stories about Margaret, who is sending money, and her son Daniel, her guardian. Pick one: we fill
          in the payment, you press <em>Send for check</em>, and a guide tells you what to do next on each screen.
        </p>
        <p className="muted">
          Between them they reach every ending a payment can have. You can play them in any order, and as often as you
          like.
        </p>
      </section>
      <ol className="scenario-grid" aria-label="Scenarios">
        {DEMO_SCENARIOS.map((sc, i) => (
          <li key={sc.id} className="card scenario-card">
            <span className="scenario-num" aria-hidden="true">
              {i + 1}
            </span>
            <h2>{sc.label.replace(/^\d+\.\s*/, '')}</h2>
            <p>{sc.hint}</p>
            <p className="muted small">{sc.shows}</p>
            <p className="scenario-outcome">
              <span className="sr-only">Ending: </span>
              <span className="chip">{sc.outcome}</span>
            </p>
            <button type="button" className="btn btn-primary" onClick={() => start(sc.id)}
              aria-label={`Try scenario ${i + 1}: ${sc.label.replace(/^\d+\.\s*/, '')}`}>
              Try it
            </button>
          </li>
        ))}
      </ol>
    </div>
  )
}
