import { useEffect, useState } from 'react'
import { api } from './api'
import type { Health } from './types'

// The backend's configuration (public demo or not, AI replayed or live), fetched once per page load and shared.
let pending: Promise<Health | null> | null = null

export function loadHealth(): Promise<Health | null> {
  if (!pending) {
    pending = api.health().catch(() => {
      pending = null // try again next time: the server may still be waking up
      return null
    })
  }
  return pending
}

export function useHealth(): Health | null {
  const [health, setHealth] = useState<Health | null>(null)
  useEffect(() => {
    let alive = true
    void loadHealth().then((h) => alive && setHealth(h))
    return () => {
      alive = false
    }
  }, [])
  return health
}
