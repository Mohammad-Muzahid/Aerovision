import { describe, expect, it } from 'vitest'
import { placeCameras } from '../components/cctv'

const PLANNED = [
  { id: 'CAM-05', x: 500, y: 238, heading: 90 },
  { id: 'CAM-06', x: 255, y: 105, heading: 180 },
]

describe('camera icons on the maps', () => {
  it('a calibrated camera takes over the nearest planned position: one icon, not two', () => {
    // coverage near CAM-06 (51 m, 21 m), bottom row of the image first
    const coverage: [number, number][] = [[30, 26], [28, 18], [70, 18], [72, 26]]
    const placed = placeCameras(PLANNED, [{ camera_id: 'cam-1', coverage }], 5, () => 'Phone 3')
    expect(placed).toHaveLength(2)
    expect(placed.find((p) => p.key === 'CAM-06')).toMatchObject({ real: 'cam-1', label: 'Phone 3' })
    expect(placed.find((p) => p.key === 'CAM-05')).toMatchObject({ real: null, label: 'CAM-05' })
  })

  it('gives a camera its own icon when no planned position is free', () => {
    const coverage: [number, number][] = [[30, 26], [28, 18], [70, 18], [72, 26]]
    const real = ['a', 'b', 'c'].map((id) => ({ camera_id: id, coverage }))
    const placed = placeCameras(PLANNED, real, 5, (id) => id)
    expect(placed).toHaveLength(3)
    expect(placed.filter((p) => p.real)).toHaveLength(3)
  })
})

describe('room mode floor plan', () => {
  it('fits your room to the map and keeps metres exact', async () => {
    const { roomPlan, TERMINAL_PLAN } = await import('../config/floorPlan')
    const room = roomPlan(6, 5)
    expect(room.viewW / room.U).toBeCloseTo(6)
    expect(room.viewH / room.U).toBeCloseTo(5)
    expect(room.viewH).toBeLessThanOrEqual(600)
    expect(room.planned).toEqual([]) // no made-up cameras in your room
    expect(TERMINAL_PLAN.width / TERMINAL_PLAN.height).toBeCloseTo(1000 / 520)
  })
})
