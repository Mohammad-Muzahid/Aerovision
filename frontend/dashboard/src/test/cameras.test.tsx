import { fireEvent, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Camera } from '../api/types'
import { phoneUrl } from '../config/phoneApps'
import { renderAt } from './render'

const PHONE: Camera = {
  id: 'cam-a1b2c3', name: 'Phone 1', kind: 'stream', target: 'http://192.168.1.23:8080/video', enabled: true, mirror: false,
  created_at: '2026-11-24T10:00:00+00:00',
  stats: {
    state: 'live', last_error: null, device: 'mps', resolution: [1280, 720], capture_fps: 29.8, processed_fps: 24.1,
    dropped_frames: 12, counts: { person: 3, suitcase: 1 }, unique_track_ids: 5, frames_processed: 900, uptime_seconds: 37, last_frame_at: 1795000000.0,
    stage_ms: { preprocess: 1.1, inference: 6.4, postprocess: 0.6, tracking: 0.9, draw: 1.2, encode: 3.3, detect_track_total: 9.0, end_to_end: 48.2 },
    active_tracks: [{ track_id: 4, label: 'person', confidence: 0.88, age_seconds: 12.5, global_id: null }],
  },
}
const DOWN: Camera = {
  ...PHONE, id: 'cam-d4e5f6', name: 'Phone 2', target: 'http://192.168.1.24:8080/video',
  stats: { ...PHONE.stats!, state: 'reconnecting', last_error: 'Could not connect to http://192.168.1.24:8080/video.', processed_fps: null },
}

let cameras: Camera[] = []
const calls: { url: string; init?: RequestInit }[] = []

beforeEach(() => {
  calls.length = 0
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, init })
    if (url === '/api/v1/cameras' && init?.method === 'POST') return new Response(JSON.stringify(PHONE), { status: 201 })
    if (url === '/api/v1/cameras') return new Response(JSON.stringify(cameras))
    return new Response('{}', { status: 404 })
  }))
})
afterEach(() => vi.unstubAllGlobals())

describe('phone stream addresses', () => {
  it('builds the address each Android app streams on', () => {
    expect(phoneUrl('ipwebcam', '192.168.1.23', '')).toBe('http://192.168.1.23:8080/video')
    expect(phoneUrl('droidcam', ' 10.0.0.7 ', '')).toBe('http://10.0.0.7:4747/video')
    expect(phoneUrl('custom', '', 'rtsp://10.0.0.7:8554/live')).toBe('rtsp://10.0.0.7:8554/live')
  })
  it('rejects addresses that are not an IPv4 address or a full URL', () => {
    expect(phoneUrl('ipwebcam', '192.168.1', '')).toBeNull()
    expect(phoneUrl('ipwebcam', '192.168.1.300', '')).toBeNull()
    expect(phoneUrl('custom', '', '192.168.1.23:8080')).toBeNull()
  })
})

describe('Camera wall on the Command Centre', () => {
  it('invites adding a camera when there are none', async () => {
    cameras = []
    renderAt('/')
    expect(await screen.findByText('No cameras yet')).toBeInTheDocument()
  })

  it('shows measured stats for a live camera and the reason a camera is down', async () => {
    cameras = [PHONE, DOWN]
    renderAt('/')
    const live = await screen.findByRole('region', { name: 'Phone 1' })
    expect(within(live).getByText('Live')).toBeInTheDocument()
    expect(within(live).getByText('24.1')).toBeInTheDocument()
    expect(within(live).getByText('48 ms')).toBeInTheDocument() // capture to annotated frame
    const down = screen.getByRole('region', { name: 'Phone 2' })
    expect(within(down).getByText('Reconnecting')).toBeInTheDocument()
    expect(within(down).getByText(/Could not connect/)).toBeInTheDocument()
    expect(within(down).getAllByText('—').length).toBeGreaterThan(0) // no numbers for a camera that is not live
  })

  it('sends the old Live Cameras address to the Command Centre', async () => {
    cameras = [PHONE]
    renderAt('/cameras')
    expect(await screen.findByRole('region', { name: 'Phone 1' })).toBeInTheDocument()
  })

  it('adds an Android phone from its IP address', async () => {
    cameras = []
    renderAt('/')
    fireEvent.click((await screen.findAllByRole('button', { name: 'Add camera' }))[0])
    fireEvent.click(screen.getByRole('button', { name: /Android phone/ }))
    fireEvent.change(screen.getByLabelText('Phone IP address'), { target: { value: '192.168.1.23' } })
    expect(screen.getByText('Will connect to http://192.168.1.23:8080/video')).toBeInTheDocument()
    fireEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Add camera' }))
    await vi.waitFor(() => expect(calls.some((c) => c.init?.method === 'POST')).toBe(true))
    const post = calls.find((c) => c.init?.method === 'POST')!
    expect(JSON.parse(String(post.init!.body))).toEqual({ name: 'Phone 1', kind: 'stream', target: 'http://192.168.1.23:8080/video' })
  })
})

describe('Computer Vision', () => {
  it('shows the measured stage timings and the objects tracked now', async () => {
    cameras = [PHONE]
    renderAt('/vision?camera=cam-a1b2c3')
    const timing = await screen.findByRole('region', { name: 'Pipeline timing' })
    expect(within(timing).getByText('6.40 ms')).toBeInTheDocument()
    expect(within(timing).getByText('13.5 ms')).toBeInTheDocument() // the sum of the six stages
    const tracks = screen.getByRole('region', { name: 'Objects tracked now' })
    expect(within(tracks).getByText('#4')).toBeInTheDocument()
    // the same controls and figures as the camera wall, without "open" (this is the camera's page)
    expect(screen.getByRole('button', { name: 'Switch off' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Remove camera' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Open in Computer Vision' })).toBeNull()
    expect(screen.getAllByText('48 ms').length).toBe(2) // Delay figure and the Stream panel
  })
})
