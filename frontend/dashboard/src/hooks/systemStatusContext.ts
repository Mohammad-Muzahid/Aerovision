import { createContext, useContext } from 'react'
import type { ComponentStatus, HardwareResponse, HealthResponse } from '../api/types'
import type { Polled } from './usePolling'

export interface SystemStatusValue {
  health: Polled<HealthResponse>
  components: Polled<ComponentStatus[]>
  hardware: Polled<HardwareResponse>
}

export const SystemStatusContext = createContext<SystemStatusValue | null>(null)

export function useSystemStatus(): SystemStatusValue {
  const v = useContext(SystemStatusContext)
  if (!v) throw new Error('useSystemStatus must be used inside SystemStatusProvider')
  return v
}
