import type { ComponentStatus, HardwareResponse, HealthResponse } from './types'

const BASE = import.meta.env.VITE_API_BASE_URL ?? ''

export class ApiError extends Error {
  readonly status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

/** A typed GET that also reports the measured round-trip time in milliseconds. */
export async function getJson<T>(path: string, signal?: AbortSignal): Promise<{ data: T; ms: number }> {
  const start = performance.now()
  const res = await fetch(`${BASE}${path}`, { signal, headers: { Accept: 'application/json' } })
  const ms = performance.now() - start
  if (!res.ok) throw new ApiError(res.status, `${path} answered ${res.status}`)
  return { data: (await res.json()) as T, ms }
}

export const api = {
  health: (s?: AbortSignal) => getJson<HealthResponse>('/health', s),
  systemStatus: (s?: AbortSignal) => getJson<ComponentStatus[]>('/api/v1/system/status', s),
  hardware: (s?: AbortSignal) => getJson<HardwareResponse>('/api/v1/system/hardware', s),
}
