import { api } from '../api/client'
import { DEFAULT_LAYOUT, planFrom, type FloorPlan } from '../config/floorPlan'
import { usePolling } from './usePolling'

/** Your saved floor plan (rooms, walls, camera positions); one 6 m × 5 m room until it has loaded. */
export function useFloorPlan(refresh = 0): FloorPlan & { loaded: boolean } {
  const layout = usePolling((s) => api.layout(s), 30000, refresh)
  return { ...planFrom(layout.data ?? DEFAULT_LAYOUT), loaded: !!layout.data }
}
