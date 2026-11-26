import { api } from '../api/client'
import { roomPlan, TERMINAL_PLAN, type FloorPlan } from '../config/floorPlan'
import { usePolling } from './usePolling'

/** The floor plan chosen in settings (terminal or your room); the terminal until settings have loaded. */
export function useFloorPlan(refresh = 0): FloorPlan {
  const settings = usePolling((s) => api.settings(s), 30000, refresh)
  const v = settings.data?.values
  return v?.floor_plan === 'room' ? roomPlan(v.room_width, v.room_depth) : TERMINAL_PLAN
}
