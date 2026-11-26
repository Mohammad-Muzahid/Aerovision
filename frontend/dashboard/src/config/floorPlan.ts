import { PLANNED_CAMERAS, type PlannedCamera, UNITS_PER_METRE, ZONES, type Zone } from './terminal'

/**
 * The floor the maps draw: the simulated terminal (demo), or your own room (Settings → 3D Spatial View, room
 * mode). Positions everywhere are metres from the top-left corner; `U` turns metres into map units.
 */
export interface FloorPlan {
  kind: 'terminal' | 'room'
  name: string
  width: number // metres
  height: number
  U: number // map units per metre
  viewW: number
  viewH: number
  grid: number // metres between grid lines
  zones: Zone[]
  planned: PlannedCamera[]
}

export const TERMINAL_PLAN: FloorPlan = {
  kind: 'terminal', name: 'Terminal', width: 200, height: 104, U: UNITS_PER_METRE, viewW: 1000, viewH: 520, grid: 10,
  zones: ZONES, planned: PLANNED_CAMERAS,
}

export function roomPlan(width: number, depth: number): FloorPlan {
  const U = Math.min(1000 / width, 600 / depth)
  const viewW = width * U, viewH = depth * U
  return {
    kind: 'room', name: 'Your room', width, height: depth, U, viewW, viewH, grid: 1, planned: [],
    zones: [{ id: 'room', name: `Your room · ${width} m × ${depth} m`, kind: 'landside', x: 0, y: 0, w: viewW, h: viewH }],
  }
}
