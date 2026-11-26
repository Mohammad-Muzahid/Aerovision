import type { Camera } from '../api/types'
import { tokens } from '../theme/tokens'

/** A CCTV camera on a wall mount, facing right, in a 24 x 24 box (Material Icons has no CCTV glyph). */
export const CCTV_PATH =
  'M2.5 5h2.2v10H2.5z M4.7 9.1h3.1v1.9H4.7z M7.4 6.2l11.4 3.1-1.4 5.1L6 11.3z M18.9 9.9l2.7.7-.9 3.3-2.7-.7z'

export type CameraTone = 'live' | 'inactive' | 'failed' | 'planned'

export const TONE_COLOUR: Record<CameraTone, string> = {
  live: tokens.status.healthy,
  inactive: tokens.status.warning,
  failed: tokens.status.critical,
  planned: tokens.status.idle,
}

export const TONE_LABEL: Record<CameraTone, string> = {
  live: 'Camera live',
  inactive: 'Camera off or starting',
  failed: 'Camera failed',
  planned: 'Planned position (no camera)',
}

/** Green when live, amber when switched off or starting, red when it cannot connect or reports an error. */
export function cameraTone(camera: Camera | undefined): CameraTone {
  if (!camera) return 'failed'
  if (!camera.enabled) return 'inactive'
  const state = camera.stats?.state
  if (state === 'live') return 'live'
  if (state === 'reconnecting' || camera.stats?.last_error) return 'failed'
  return 'inactive'
}

/** Where a calibrated camera stands on the floor and which way it looks, from its coverage polygon: the polygon
 * starts with the image's bottom row (nearest the camera) on both sides, so the camera is just behind that edge. */
export function cameraPose(coverage: [number, number][]): { x: number; y: number; heading: number } | null {
  if (coverage.length < 4) return null
  const n = coverage.length
  const [l0, r0] = [coverage[0], coverage[n - 1]]
  const [lf, rf] = [coverage[n / 2 - 1], coverage[n / 2]]
  const near = [(l0[0] + r0[0]) / 2, (l0[1] + r0[1]) / 2]
  const far = [(lf[0] + rf[0]) / 2, (lf[1] + rf[1]) / 2]
  const dx = far[0] - near[0], dy = far[1] - near[1]
  const len = Math.hypot(dx, dy) || 1
  const back = Math.min(2, len * 0.15) // metres behind the nearest visible floor
  return { x: near[0] - (dx / len) * back, y: near[1] - (dy / len) * back, heading: (Math.atan2(dy, dx) * 180) / Math.PI }
}

export interface MapCamera {
  key: string // planned id, or the real camera id when no planned position is free
  x: number // floor metres
  y: number
  heading: number
  real: string | null // the real camera's id, null for a planned position with no camera
  label: string
}

/**
 * One icon per camera position. Each calibrated camera takes over the nearest free planned position (so that
 * icon turns green, amber or red instead of a second icon appearing next to it); its coverage still shows what
 * it really sees. A calibrated camera with no free planned position left gets its own icon at its estimated pose.
 */
export function placeCameras(
  planned: { id: string; x: number; y: number; heading: number }[], // map units
  real: { camera_id: string; coverage: [number, number][] }[],
  unitsPerMetre: number,
  nameOf: (id: string) => string,
  bounds?: [number, number], // floor size in metres: icons stay inside it (your room's walls)
): MapCamera[] {
  const slots: MapCamera[] = planned.map((p) => ({ key: p.id, x: p.x / unitsPerMetre, y: p.y / unitsPerMetre, heading: p.heading, real: null, label: p.id }))
  const extra: MapCamera[] = []
  for (const c of real) {
    if (c.coverage.length < 3) continue
    const pose = cameraPose(c.coverage)
    const at = pose ? { ...pose } : {
      x: c.coverage.reduce((a, p) => a + p[0], 0) / c.coverage.length,
      y: c.coverage.reduce((a, p) => a + p[1], 0) / c.coverage.length, heading: 0,
    }
    if (bounds) {
      const m = Math.min(0.25, bounds[0] / 10, bounds[1] / 10)
      at.x = Math.min(bounds[0] - m, Math.max(m, at.x))
      at.y = Math.min(bounds[1] - m, Math.max(m, at.y))
    }
    const free = slots.filter((s) => s.real === null)
    const best = free.sort((a, b) => Math.hypot(a.x - at.x, a.y - at.y) - Math.hypot(b.x - at.x, b.y - at.y))[0]
    if (best) Object.assign(best, { real: c.camera_id, label: nameOf(c.camera_id) })
    else extra.push({ key: c.camera_id, ...at, real: c.camera_id, label: nameOf(c.camera_id) })
  }
  return [...slots, ...extra]
}
