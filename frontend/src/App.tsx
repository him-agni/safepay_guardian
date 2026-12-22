import { useEffect } from 'react'
import { TryPage } from './demo/TryPage'
import { GuardianArea } from './guardian/GuardianArea'
import { useHealth } from './health'
import { HomePage } from './home/HomePage'
import { go, useHashRoute } from './hooks'
import { BrandMark, MoonIcon, SunIcon } from './icons'
import { PaymentPage } from './sender/PaymentPage'
import { SendPage } from './sender/SendPage'
import { setTheme, useTheme } from './theme'

type Role = 'home' | 'sender' | 'guardian'

function ThemeToggle() {
  const theme = useTheme()
  const next = theme === 'dark' ? 'light' : 'dark'
  return (
    <button type="button" className="theme-toggle" onClick={() => setTheme(next)}
      aria-label={`Switch to ${next} mode`} title={`Switch to ${next} mode`}>
      {theme === 'dark' ? <SunIcon /> : <MoonIcon />}
    </button>
  )
}

function Header({ role, wide }: { role: Role; wide: string }) {
  return (
    <header className={`app-header role-${role}${wide}`}>
      <div className="app-header-inner">
        <a href="#/" className="brand" aria-label="SafePay Guardian, home">
          <BrandMark />
          SafePay Guardian
        </a>
        <span className="sandbox-label" title="PayPal sandbox: no real money moves" aria-label="PayPal sandbox: test money only">
          Test money only
        </span>
        <nav className="role-switch" aria-label="Choose who you are">
          <button type="button" aria-pressed={role === 'sender'} onClick={() => go('/send')}>
            I am the sender
          </button>
          <button type="button" aria-pressed={role === 'guardian'} onClick={() => go('/guardian')}>
            I am the guardian
          </button>
        </nav>
        <ThemeToggle />
      </div>
    </header>
  )
}

const REAL_SANDBOX_RUNS = 'https://github.com/him-agni/safepay_guardian/blob/main/test-runs/LOG.md'

/** On the hosted demo: what is real and what is simulated, and where to start. */
function PublicDemoBanner() {
  const health = useHealth()
  if (!health?.public_demo) return null
  return (
    <div className="public-banner" role="note">
      <div className="public-banner-inner">
        <span>
          <strong>Public demo.</strong> A simulated PayPal and stored AI answers, so no keys are needed. Your payments
          are private to this browser and cleared after an hour.
        </span>
        <span className="public-banner-links">
          <a href="#/try">Try a scenario</a>
          <a href={REAL_SANDBOX_RUNS} target="_blank" rel="noreferrer">
            See it on the real PayPal sandbox
          </a>
        </span>
      </div>
    </div>
  )
}

const TITLES: Record<Role, string> = {
  home: 'SafePay Guardian · A second look before money leaves',
  sender: 'SafePay Guardian · Send money',
  guardian: 'SafePay Guardian · Guardian',
}

export default function App() {
  const publicDemo = useHealth()?.public_demo
  const [section = 'home', ...rest] = useHashRoute()
  const id = rest[0]
  const role: Role = section === 'guardian' ? 'guardian' : section === 'send' ? 'sender' : 'home'
  const trying = section === 'try'
  const path = rest.join('/')
  const wide = role === 'guardian' && rest[0] === 'activity' ? ' wide' : ''

  useEffect(() => {
    document.title = trying ? 'SafePay Guardian · Try a scenario' : TITLES[role]
    window.scrollTo(0, 0)
  }, [role, path, trying])

  return (
    <>
      <Header role={role} wide={wide} />
      <PublicDemoBanner />
      <main className={`app-main role-${trying ? 'sender' : role}${wide}`}>
        {role === 'guardian' ? (
          <GuardianArea parts={rest} />
        ) : role === 'sender' ? (
          id ? <PaymentPage key={id} id={id} /> : <SendPage />
        ) : trying ? (
          <TryPage />
        ) : (
          <HomePage />
        )}
      </main>
      <footer className={`app-footer role-${role}${wide}`}>
        {publicDemo
          ? 'Demo of a protection workflow. Here PayPal is simulated; run locally, the same flow uses the PayPal sandbox.'
          : 'Demo of a protection workflow on the PayPal sandbox.'}{' '}
        The risk level is a decision aid, not a fraud probability. There is no real login.
      </footer>
    </>
  )
}
