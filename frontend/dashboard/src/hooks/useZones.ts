import { useCallback, useState } from 'react'
import { api } from '../api/client'
import type { Zone } from '../api/types'
import { usePolling } from './usePolling'

export function useZones(intervalMs = 1000) {
  const [nonce, setNonce] = useState(0)
  const polled = usePolling((s) => api.zones(s), intervalMs, nonce)
  const refresh = useCallback(() => setNonce((n) => n + 1), [])
  return { ...polled, zones: polled.data ?? [], refresh }
}

export function useAlerts(intervalMs = 2000) {
  const polled = usePolling((s) => api.alerts(s), intervalMs)
  return { ...polled, active: polled.data?.active ?? [], recent: polled.data?.recent ?? [] }
}

/** Zone summary for KPIs. Null when no zone has a live camera (shown as a dash, not 0). */
export function zoneTotals(zones: Zone[]) {
  const live = zones.filter((z) => z.stats)
  if (live.length === 0) return null
  const withCap = live.filter((z) => z.capacity)
  // with capacities, busiest means fullest; without any, it means the most people
  const busiest = withCap.length
    ? withCap.reduce((a, b) => (b.stats!.occupancy / b.capacity! > a.stats!.occupancy / a.capacity! ? b : a))
    : live.reduce((a, b) => (b.stats!.occupancy > a.stats!.occupancy ? b : a))
  return {
    busiest,
    busiestPct: busiest.capacity ? Math.round((100 * busiest.stats!.occupancy) / busiest.capacity) : null,
    over: live.filter((z) => z.stats!.level === 'over').length,
    withCapacity: withCap.length,
  }
}

export const ZONE_KIND_LABEL: Record<Zone['kind'], string> = {
  queue: 'Queue', check_in: 'Check-in', security: 'Security', gate: 'Gate', baggage: 'Baggage', general: 'General',
}

export function formatSeconds(s: number | null | undefined): string {
  if (s === null || s === undefined) return '—'
  if (s < 60) return `${Math.round(s)} s`
  return `${Math.floor(s / 60)} min ${Math.round(s % 60)} s`
}
