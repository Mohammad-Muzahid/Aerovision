import { describe, expect, it } from 'vitest'
import { placeCameras } from '../components/cctv'
import { addRoom, DEFAULT_LAYOUT, mountCamera, placeDoor, planFrom, snapPoint, solidWalls, type FloorLayout } from '../config/floorPlan'

const coverage: [number, number][] = [[2, 3], [1.8, 1.5], [4.2, 1.5], [4, 3]] // bottom row of the image first

describe('camera icons on the maps', () => {
  it('a placed camera stands where you put it; one icon, even when it is calibrated too', () => {
    const pins = [{ camera_id: 'cam-1', x: 0, y: 2.5, heading: 0 }]
    const placed = placeCameras(pins, [{ camera_id: 'cam-1', coverage }], () => 'Phone 3', [6, 5])
    expect(placed).toEqual([{ key: 'cam-1', x: 0, y: 2.5, heading: 0, real: 'cam-1', label: 'Phone 3', pinned: true }])
  })

  it('a calibrated camera you have not placed gets an estimated position inside the floor', () => {
    const placed = placeCameras([], [{ camera_id: 'a', coverage }], (id) => id, [6, 5])
    expect(placed).toHaveLength(1)
    expect(placed[0].pinned).toBe(false)
    expect(placed[0].y).toBeLessThanOrEqual(5 - 0.25)
  })
})

describe('floor plan', () => {
  it('fits the floor to the map and keeps metres exact', () => {
    const plan = planFrom(DEFAULT_LAYOUT)
    expect(plan.viewW / plan.U).toBeCloseTo(6)
    expect(plan.viewH / plan.U).toBeCloseTo(5)
    expect(plan.viewH).toBeLessThanOrEqual(600)
  })

  it('adds a room beside another, lined up with it', () => {
    const out = addRoom(DEFAULT_LAYOUT, 'room-1', 'right', 3, 4, 'Store')
    if ('error' in out) throw new Error(out.error)
    expect(out.shift).toEqual([0, 0])
    expect(out.layout.rooms[1]).toMatchObject({ name: 'Store', x: 6, y: 0, width: 3, depth: 4 })
    expect(planFrom(out.layout).width).toBe(9)
  })

  it('a room on the left moves everything right, and reports how far', () => {
    const start: FloorLayout = { ...DEFAULT_LAYOUT, walls: [{ x1: 1, y1: 1, x2: 2, y2: 1 }], cameras: [{ camera_id: 'c', x: 0, y: 1, heading: 0 }] }
    const out = addRoom(start, 'room-1', 'left', 4, 5, 'Hall')
    if ('error' in out) throw new Error(out.error)
    expect(out.shift).toEqual([4, 0])
    expect(out.layout.rooms[0].x).toBe(4)
    expect(out.layout.rooms[1].x).toBe(0)
    expect(out.layout.walls[0]).toMatchObject({ x1: 5, x2: 6 })
    expect(out.layout.cameras[0].x).toBe(4)
  })

  it('refuses a room that would overlap another', () => {
    const two = addRoom(DEFAULT_LAYOUT, 'room-1', 'right', 3, 4, 'Store')
    if ('error' in two) throw new Error(two.error)
    const out = addRoom(two.layout, 'room-1', 'right', 2, 2, 'Again')
    expect(out).toMatchObject({ error: expect.stringContaining('overlap Store') })
  })

  it('mounts a camera clicked near a wall on the wall, facing into the room', () => {
    const left = mountCamera(DEFAULT_LAYOUT, [0.3, 2])
    expect(left).toMatchObject({ x: 0, y: 2, heading: 0, onWall: true }) // left wall: faces right
    const top = mountCamera(DEFAULT_LAYOUT, [3, 0.2])
    expect(top).toMatchObject({ x: 3, y: 0, heading: 90, onWall: true }) // top wall: faces down the map
    const middle = mountCamera(DEFAULT_LAYOUT, [2, 2.5])
    expect(middle).toMatchObject({ onWall: false, heading: 0 }) // free-standing: faces the middle of the room
  })

  it('pencil points snap to corners, 10 cm and straight lines', () => {
    expect(snapPoint(DEFAULT_LAYOUT, [5.9, 0.15])).toEqual([6, 0])
    expect(snapPoint(DEFAULT_LAYOUT, [2.04, 3.33])).toEqual([2, 3.3])
    expect(snapPoint(DEFAULT_LAYOUT, [4.02, 3.2], [2, 3])).toEqual([4, 3]) // nearly horizontal: kept level
  })
})

describe('walls and doors', () => {
  const two = addRoom(DEFAULT_LAYOUT, 'room-1', 'right', 3, 5, 'Store')
  if ('error' in two) throw new Error(two.error)
  it('every room side is a wall, and a side two rooms share is built once', () => {
    const walls = solidWalls(two.layout)
    const at6 = walls.filter(([a, b]) => a[0] === 6 && b[0] === 6)
    expect(at6).toEqual([[[6, 0], [6, 5]]])
    expect(walls.filter(([a, b]) => a[1] === 0 && b[1] === 0)).toEqual([[[0, 0], [9, 0]]]) // top sides merge into one
  })
  it('a click on a wall puts a 0.9 m door there; a drag along it sets the width', () => {
    expect(placeDoor(two.layout, [6.2, 2])).toEqual({ x1: 6, y1: 1.55, x2: 6, y2: 2.45 })
    expect(placeDoor(two.layout, [6, 1], [6.1, 3])).toEqual({ x1: 6, y1: 1, x2: 6, y2: 3 })
    expect(placeDoor(two.layout, [3, 0.05], null)).toEqual({ x1: 2.55, y1: 0, x2: 3.45, y2: 0 })
    expect(placeDoor(two.layout, [3, 2.5])).toBeNull() // middle of a room: no wall near
    expect(placeDoor(two.layout, [0.1, 0.1])?.x1).toBe(0) // near a corner: kept on the wall
  })
  it('a door leaves a gap in its wall', () => {
    const door = placeDoor(two.layout, [6, 2])!
    const walls = solidWalls({ ...two.layout, doors: [door] })
    expect(walls.filter(([a, b]) => a[0] === 6 && b[0] === 6)).toEqual([[[6, 0], [6, 1.55]], [[6, 2.45], [6, 5]]])
  })
})
