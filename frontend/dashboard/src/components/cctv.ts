import type { Camera } from '../api/types'
import type { CameraPin } from '../config/floorPlan'
import { tokens } from '../theme/tokens'

/** A CCTV camera on a wall mount, facing right, in a 24 x 24 box (Material Icons has no CCTV glyph). */
export const CCTV_PATH =
  'M2.5 5h2.2v10H2.5z M4.7 9.1h3.1v1.9H4.7z M7.4 6.2l11.4 3.1-1.4 5.1L6 11.3z M18.9 9.9l2.7.7-.9 3.3-2.7-.7z'

export type CameraTone = 'live' | 'inactive' | 'failed'

export const TONE_COLOUR: Record<CameraTone, string> = {
  live: tokens.status.healthy,
  inactive: tokens.status.warning,
  failed: tokens.status.critical,
}

export const TONE_LABEL: Record<CameraTone, string> = {
  live: 'Camera live',
  inactive: 'Camera off or starting',
  failed: 'Camera failed',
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
  key: string
  x: number // floor metres
  y: number
  heading: number
  real: string // the camera's id
  label: string
  pinned: boolean // placed by hand on the floor plan; otherwise estimated from its calibration
}

/**
 * One icon per camera: where you placed it on the floor plan, or, for a calibrated camera you have not placed,
 * where its calibration says it stands (kept inside the floor).
 */
export function placeCameras(
  pins: CameraPin[],
  real: { camera_id: string; coverage: [number, number][] }[],
  nameOf: (id: string) => string,
  bounds: [number, number], // floor size in metres
): MapCamera[] {
  const out: MapCamera[] = pins.map((p) => ({ key: p.camera_id, x: p.x, y: p.y, heading: p.heading, real: p.camera_id, label: nameOf(p.camera_id), pinned: true }))
  for (const c of real) {
    if (c.coverage.length < 3 || pins.some((p) => p.camera_id === c.camera_id)) continue
    const pose = cameraPose(c.coverage)
    const at = pose ? { ...pose } : {
      x: c.coverage.reduce((a, p) => a + p[0], 0) / c.coverage.length,
      y: c.coverage.reduce((a, p) => a + p[1], 0) / c.coverage.length, heading: 0,
    }
    const m = Math.min(0.25, bounds[0] / 10, bounds[1] / 10)
    at.x = Math.min(bounds[0] - m, Math.max(m, at.x))
    at.y = Math.min(bounds[1] - m, Math.max(m, at.y))
    out.push({ key: c.camera_id, ...at, real: c.camera_id, label: nameOf(c.camera_id), pinned: false })
  }
  return out
}

/** Map units to move an icon from its mount point so its back sits against the wall, on the side it faces. */
export function offWall(heading: number, by: number): [number, number] {
  const r = (heading * Math.PI) / 180
  return [Math.cos(r) * by, Math.sin(r) * by]
}
