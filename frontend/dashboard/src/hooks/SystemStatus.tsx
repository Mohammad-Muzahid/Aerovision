import type { ReactNode } from 'react'
import { api } from '../api/client'
import { SystemStatusContext } from './systemStatusContext'
import { usePolling } from './usePolling'

/** One place that polls the API, so the top bar and every page share the same readings. */
export function SystemStatusProvider({ children }: { children: ReactNode }) {
  const health = usePolling(api.health, 5_000)
  const components = usePolling(api.systemStatus, 10_000)
  const hardware = usePolling(api.hardware, 60_000)
  return <SystemStatusContext.Provider value={{ health, components, hardware }}>{children}</SystemStatusContext.Provider>
}
