import { screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { NAVIGATION } from '../config/navigation'
import { renderAt } from './render'

const RESPONSES: Record<string, unknown> = {
  '/health': { status: 'ok', service: 'AeroVision 3D', version: '0.1.0' },
  '/api/v1/system/status': [
    { name: 'API', state: 'healthy', detail: 'Serving requests', phase: null },
    { name: 'Kafka', state: 'not_configured', detail: 'Not configured yet', phase: 'Phase 6' },
  ],
  '/api/v1/system/hardware': {
    machine: 'arm64', system: 'Darwin', torch_installed: true, torch_version: '2.x', mps_available: true,
    cuda_available: false, cuda_devices: [], selected_backend: 'auto', best_device: 'mps',
  },
  '/api/v1/cameras': [],
  '/api/v1/zones': [],
  '/api/v1/alerts': { active: [], recent: [] },
  '/api/v1/incidents': { counts: { active: 0, critical_active: 0, total: 0 }, incidents: [] },
}

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const body = RESPONSES[url]
    return new Response(JSON.stringify(body ?? {}), { status: body ? 200 : 404 })
  }))
})
afterEach(() => vi.unstubAllGlobals())

describe('dashboard shell', () => {
  it('lists every section in the navigation', () => {
    renderAt('/')
    const nav = screen.getByRole('navigation', { name: 'Main' })
    for (const s of NAVIGATION) expect(within(nav).getByText(s.label)).toBeInTheDocument()
  })

  it('shows live component status from the API on the Command Centre', async () => {
    renderAt('/')
    expect(screen.getByRole('heading', { level: 1, name: 'Command Centre' })).toBeInTheDocument()
    const status = screen.getByRole('region', { name: 'Platform status' })
    expect(await within(status).findByText('Kafka')).toBeInTheDocument()
    expect(within(status).getByText('Not connected')).toBeInTheDocument()
    expect(await screen.findByText('Apple GPU (Metal / MPS)')).toBeInTheDocument()
  })

  it('never shows a number for metrics the pipeline does not produce yet', () => {
    renderAt('/')
    const fps = screen.getByLabelText('Pipeline FPS')
    expect(within(fps).getByText('—')).toBeInTheDocument()
    expect(within(fps).getByText('Live Cameras')).toBeInTheDocument()
  })

  it('shows an empty incident queue rather than invented incidents', async () => {
    renderAt('/incidents')
    expect(screen.getByRole('heading', { level: 1, name: 'Incidents' })).toBeInTheDocument()
    expect(await screen.findByText('No active incidents')).toBeInTheDocument()
  })

  it('3D Spatial View explains when the browser cannot draw 3D', () => {
    renderAt('/spatial')
    expect(screen.getByRole('heading', { level: 1, name: '3D Spatial View' })).toBeInTheDocument()
    expect(screen.getByText(/cannot draw 3D/)).toBeInTheDocument()
  })

  it('shows Re-ID as not running rather than inventing identities', async () => {
    renderAt('/reid')
    expect(screen.getByRole('heading', { level: 1, name: 'Re-ID Intelligence' })).toBeInTheDocument()
    expect(await screen.findByText(/Re-ID not running|Re-ID failed/)).toBeInTheDocument()
  })

  it('reports the API as down when it cannot be reached', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('', { status: 503 })))
    renderAt('/health')
    expect(await screen.findAllByText('Down')).not.toHaveLength(0)
  })
})
