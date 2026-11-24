import { screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Alerts, Occupancy, Zone } from '../api/types'
import { formatSeconds, zoneTotals } from '../hooks/useZones'
import { renderAt } from './render'

const QUEUE: Zone = {
  id: 'zone-1', camera_id: 'cam-1', name: 'Check-in queue', kind: 'queue', capacity: 4,
  points: [[0, 0], [1, 0], [1, 1]],
  stats: { occupancy: 5, peak: 6, entries: 20, exits: 15, level: 'over', longest_dwell_seconds: 95, mean_dwell_seconds: 42, completed_visits: 15 },
}
const GATE: Zone = { ...QUEUE, id: 'zone-2', name: 'Gate', kind: 'gate', capacity: 10, stats: { ...QUEUE.stats!, occupancy: 3, level: 'normal' } }
const DARK: Zone = { ...QUEUE, id: 'zone-3', name: 'Security', kind: 'security', stats: null }
const ALERTS: Alerts = {
  active: [{ id: 'zone_over:zone-1', type: 'zone_over_capacity', severity: 'critical', title: 'Check-in queue is over capacity',
    detail: '5 people, capacity 4', source_id: 'zone-1', raised_at: new Date().toISOString(), cleared_at: null }],
  recent: [],
}
const OCC: Occupancy = {
  sample_seconds: 5, zones: [QUEUE, GATE],
  samples: [{ at: '2026-11-24T11:00:00+00:00', 'zone-1': 2, 'zone-2': null }, { at: '2026-11-24T11:00:05+00:00', 'zone-1': 5, 'zone-2': 3 }],
}

beforeEach(() => {
  const routes: Record<string, unknown> = {
    '/api/v1/zones': [QUEUE, GATE, DARK], '/api/v1/alerts': ALERTS, '/api/v1/analytics/occupancy': OCC,
    '/api/v1/cameras': [], '/api/v1/system/status': [], '/health': { status: 'ok', service: 'x', version: '0.3.0' },
  }
  vi.stubGlobal('fetch', vi.fn(async (url: string) => new Response(JSON.stringify(routes[url] ?? {}), { status: url in routes ? 200 : 404 })))
})
afterEach(() => vi.unstubAllGlobals())

describe('zone summaries', () => {
  it('finds the busiest zone by share of capacity and counts zones over it', () => {
    const t = zoneTotals([QUEUE, GATE, DARK])!
    expect(t.busiest?.id).toBe('zone-1')
    expect(t.busiestPct).toBe(125)
    expect(t.over).toBe(1)
    expect(zoneTotals([DARK])).toBeNull() // no live zone: a dash, not zero
  })
  it('formats waiting times', () => {
    expect(formatSeconds(42)).toBe('42 s')
    expect(formatSeconds(95)).toBe('1 min 35 s')
    expect(formatSeconds(null)).toBe('—')
  })
})

describe('Flight & Passenger Flow', () => {
  it('shows each zone with its level, and no numbers for a zone whose camera is not live', async () => {
    renderAt('/flow')
    const queue = await screen.findByRole('region', { name: 'Check-in queue' })
    expect(within(queue).getByText('Over capacity')).toBeInTheDocument()
    expect(within(queue).getByText('42 s')).toBeInTheDocument()
    const dark = screen.getByRole('region', { name: 'Security' })
    expect(within(dark).getByText('Camera not live')).toBeInTheDocument()
    expect(within(dark).getAllByText('—').length).toBeGreaterThan(0)
    expect(await screen.findByText('Check-in queue is over capacity')).toBeInTheDocument()
    expect(await screen.findByRole('img', { name: 'People in each zone over the last hour' })).toBeInTheDocument()
  })
})

describe('Command Centre', () => {
  it('shows live zone KPIs and active alerts', async () => {
    renderAt('/')
    const busiest = screen.getByLabelText('Busiest zone')
    expect(await within(busiest).findByText('125')).toBeInTheDocument()
    expect(within(screen.getByLabelText('Zones over capacity')).getByText('1')).toBeInTheDocument()
    const alerts = screen.getByRole('region', { name: 'Live alerts' })
    expect(await within(alerts).findByText('Check-in queue is over capacity')).toBeInTheDocument()
  })
})
