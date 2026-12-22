import { guideStep, scenarioById, scenarioForPayment, type GuideRole } from '../sender/demoScenarios'
import type { Payment } from '../types'

/** In a demo scenario, a short "what to do next" box on the sender's and the guardian's screens. */
export function DemoGuide({ p, role }: { p: Payment; role: GuideRole }) {
  const id = scenarioForPayment(p.id)
  const step = id ? guideStep(id, role, p.status) : null
  if (!id || !step) return null
  const label = scenarioById(id)?.label.replace(/^\d+\.\s*/, '')
  return (
    <aside className={`demo-guide${step.done ? ' demo-guide-done' : ''}`} aria-live="polite">
      <span className="demo-guide-label">
        {step.done ? 'Scenario complete' : 'Demo guide: next step'}
        {label && <span className="muted"> · {label}</span>}
      </span>
      <p>{step.text}</p>
      {step.done && (
        <a className="btn btn-secondary btn-small" href="#/try">
          Choose another scenario
        </a>
      )}
    </aside>
  )
}
