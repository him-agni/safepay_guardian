/// <reference types="node" />
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { DEMO_SCENARIOS, guideStep, isDemoMode } from './demoScenarios'

const root = resolve(import.meta.dirname, '../../..')
const json = JSON.parse(readFileSync(resolve(root, 'demo/scenarios.json'), 'utf-8')) as {
  scenarios: { id: string; payee: string; amount: string; note: string; message: string; screenshot?: string }[]
}

describe('demo scenarios', () => {
  it('match demo/scenarios.json exactly, because the stored AI replies only match identical text', () => {
    // the same six, in a different order: visitors see the everyday one first, the file keeps the video's order
    expect(DEMO_SCENARIOS.map((s) => s.id).sort()).toEqual(json.scenarios.map((s) => s.id).sort())
    expect(DEMO_SCENARIOS).toHaveLength(6)
    for (const sc of json.scenarios) {
      const mine = DEMO_SCENARIOS.find((s) => s.id === sc.id)!
      expect(mine.payee_name).toBe(sc.payee)
      expect(mine.amount).toBe(sc.amount)
      expect(mine.note).toBe(sc.note)
      expect(mine.message_text).toBe(sc.message)
      expect(Boolean(mine.screenshot)).toBe(Boolean(sc.screenshot))
    }
  })

  it('serve the very same screenshot bytes as the backend demo uses (its stored reading is keyed by the image)', () => {
    const served = readFileSync(resolve(root, 'frontend/public/demo/bank-fraud-team-text.png'))
    const original = readFileSync(resolve(root, 'demo/screenshots/bank-fraud-team-text.png'))
    expect(served.equals(original)).toBe(true)
  })
})

type Status = Parameters<typeof guideStep>[2]
const full = json as unknown as {
  scenarios: { id: string; expect: { status: Status }; steps: { who: 'sender' | 'guardian'; action: string }[]; final: Status }[]
}

describe('demo guide', () => {
  it('says what to do next where the scenario starts, on the screen whose turn it is', () => {
    for (const sc of full.scenarios) {
      const first = sc.steps.find((s) => s.action !== 'message')
      const who = first?.who ?? 'sender'
      const step = guideStep(sc.id, who, sc.expect.status)
      expect(step, sc.id).not.toBeNull()
      // a scenario that starts at its end (sent at once) is already complete
      expect(Boolean(step?.done), sc.id).toBe(sc.expect.status === sc.final)
    }
  })

  it('marks every scenario complete at its final status, on both screens', () => {
    for (const sc of full.scenarios) {
      for (const role of ['sender', 'guardian'] as const) {
        expect(guideStep(sc.id, role, sc.final)?.done, `${sc.id} ${role}`).toBe(true)
      }
    }
  })

  it('sends the sender to the guardian when the guardian must act', () => {
    expect(guideStep('1-obvious-scam', 'sender', 'HELD')?.text).toMatch(/I am the guardian/)
    expect(guideStep('1-obvious-scam', 'guardian', 'HELD')?.text).toMatch(/Decline/)
  })

  it('tells the sender to wait when the scenario ends by timing out', () => {
    expect(guideStep('fake-approval', 'sender', 'HELD')?.text).toMatch(/Do nothing/)
  })

  it('says nothing for statuses a scenario does not use, or an unknown scenario', () => {
    expect(guideStep('everyday-gift', 'sender', 'HELD')).toBeNull()
    expect(guideStep('nope', 'sender', 'HELD')).toBeNull()
  })
})

describe('isDemoMode', () => {
  it('is on when the backend replays stored AI answers', () => {
    expect(isDemoMode({ ai: { provider: 'replay' } }, '')).toBe(true)
  })

  it('is on with ?demo, for recording against the real services', () => {
    expect(isDemoMode({ ai: { provider: 'gemini' } }, '?demo=1')).toBe(true)
    expect(isDemoMode(null, '?demo')).toBe(true)
  })

  it('is off for a normal run', () => {
    expect(isDemoMode({ ai: { provider: 'gemini' } }, '')).toBe(false)
    expect(isDemoMode(null, '')).toBe(false)
  })
})
