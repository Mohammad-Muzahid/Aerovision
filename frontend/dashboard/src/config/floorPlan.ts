/**
 * Your floor plan: rooms placed side by side, walls drawn with the pencil, doors, and where each camera is mounted.
 * Positions everywhere are metres from the top-left corner of the whole floor (x right, y down the map), the
 * same coordinates as calibration and live positions. `U` turns metres into map units.
 */
export interface Room { id: string; name: string; x: number; y: number; width: number; depth: number }
export interface Wall { x1: number; y1: number; x2: number; y2: number }
export interface Door { x1: number; y1: number; x2: number; y2: number } // an opening on a wall, end to end
export interface CameraPin { camera_id: string; x: number; y: number; heading: number } // heading: 0 = right, 90 = down
export interface FloorLayout { rooms: Room[]; walls: Wall[]; doors: Door[]; cameras: CameraPin[] }
export type Pt = [number, number]

export interface FloorPlan extends FloorLayout {
  width: number // metres: the whole floor
  height: number
  U: number // map units per metre
  viewW: number
  viewH: number
  grid: number // metres between grid lines
}

export const MAX_SIDE = 200
export const DEFAULT_LAYOUT: FloorLayout = { rooms: [{ id: 'room-1', name: 'Room 1', x: 0, y: 0, width: 6, depth: 5 }], walls: [], doors: [], cameras: [] }
export const DOOR_WIDTH = 0.9 // metres: a door you place with one click

const r3 = (v: number) => Math.round(v * 1000) / 1000

export function floorSize(l: FloorLayout): Pt {
  const xs = [1, ...l.rooms.map((r) => r.x + r.width), ...l.walls.map((w) => Math.max(w.x1, w.x2)), ...l.cameras.map((c) => c.x)]
  const ys = [1, ...l.rooms.map((r) => r.y + r.depth), ...l.walls.map((w) => Math.max(w.y1, w.y2)), ...l.cameras.map((c) => c.y)]
  return [r3(Math.max(...xs)), r3(Math.max(...ys))]
}

export function planFrom(layout: FloorLayout): FloorPlan {
  const [width, height] = floorSize(layout)
  const U = Math.min(1000 / width, 600 / height)
  return { ...layout, doors: layout.doors ?? [], width, height, U, viewW: width * U, viewH: height * U, grid: Math.max(width, height) > 40 ? 5 : 1 }
}

/** The area two rooms share, in square metres (0 when they only touch). */
function overlap(a: Room, b: Room): number {
  const w = Math.min(a.x + a.width, b.x + b.width) - Math.max(a.x, b.x)
  const h = Math.min(a.y + a.depth, b.y + b.depth) - Math.max(a.y, b.y)
  return w > 0 && h > 0 ? w * h : 0
}

/** Moves everything right and down (a room added on the left or behind would start below 0 m). */
export function shiftLayout(l: FloorLayout, dx: number, dy: number): FloorLayout {
  if (!dx && !dy) return l
  return {
    rooms: l.rooms.map((r) => ({ ...r, x: r3(r.x + dx), y: r3(r.y + dy) })),
    walls: l.walls.map((w) => ({ x1: r3(w.x1 + dx), y1: r3(w.y1 + dy), x2: r3(w.x2 + dx), y2: r3(w.y2 + dy) })),
    doors: (l.doors ?? []).map((d) => ({ x1: r3(d.x1 + dx), y1: r3(d.y1 + dy), x2: r3(d.x2 + dx), y2: r3(d.y2 + dy) })),
    cameras: l.cameras.map((c) => ({ ...c, x: r3(c.x + dx), y: r3(c.y + dy) })),
  }
}

export type Side = 'right' | 'left' | 'front' | 'behind' // front = down the map, behind = up

/**
 * Adds a room against one side of another, lined up with its top (right, left) or left (front, behind) edge.
 * Returns the new layout and how far everything moved (non-zero for a room on the left or behind), or an error.
 */
export function addRoom(l: FloorLayout, nextTo: string, side: Side, width: number, depth: number, name: string):
  { layout: FloorLayout; shift: Pt } | { error: string } {
  const at = l.rooms.find((r) => r.id === nextTo)
  if (!at) return { error: 'Choose the room it goes next to' }
  if (!(width >= 1 && width <= 60 && depth >= 1 && depth <= 60)) return { error: 'Width and depth must be 1–60 m' }
  const x = side === 'right' ? at.x + at.width : side === 'left' ? at.x - width : at.x
  const y = side === 'front' ? at.y + at.depth : side === 'behind' ? at.y - depth : at.y
  const id = `room-${Date.now().toString(36)}`
  const room: Room = { id, name: name.trim() || `Room ${l.rooms.length + 1}`, x: r3(x), y: r3(y), width, depth }
  const clash = l.rooms.find((r) => overlap(r, room) > 0.01)
  if (clash) return { error: `It would overlap ${clash.name}. Choose another side or a smaller size.` }
  const shift: Pt = [Math.max(0, -room.x), Math.max(0, -room.y)]
  const layout = shiftLayout({ ...l, rooms: [...l.rooms, room] }, shift[0], shift[1])
  const [w, h] = floorSize(layout)
  if (w > MAX_SIDE || h > MAX_SIDE) return { error: `The floor would be larger than ${MAX_SIDE} m` }
  return { layout, shift }
}

/** Another room overlaps this one (after a resize), or null. */
export function overlapping(l: FloorLayout, id: string): Room | null {
  const room = l.rooms.find((r) => r.id === id)
  return room ? (l.rooms.find((r) => r.id !== id && overlap(r, room) > 0.01) ?? null) : null
}

/** Every wall: the four sides of each room plus the walls you drew. */
export function wallSegments(l: FloorLayout): [Pt, Pt][] {
  const out: [Pt, Pt][] = []
  for (const r of l.rooms) {
    const c: Pt[] = [[r.x, r.y], [r.x + r.width, r.y], [r.x + r.width, r.y + r.depth], [r.x, r.y + r.depth]]
    c.forEach((p, i) => out.push([p, c[(i + 1) % 4]]))
  }
  for (const w of l.walls) out.push([[w.x1, w.y1], [w.x2, w.y2]])
  return out
}

/** Merges [from, to] ranges that overlap or touch. */
function mergeRanges(rs: Pt[]): Pt[] {
  const out: Pt[] = []
  for (const [a, b] of [...rs].sort((p, q) => p[0] - q[0])) {
    const last = out[out.length - 1]
    if (last && a <= last[1] + 0.001) last[1] = Math.max(last[1], b)
    else out.push([a, b])
  }
  return out
}

/** Where a door lies along a wall, in metres from the wall's start, or null when it is not on that wall. */
function doorSpan([a, b]: [Pt, Pt], d: Door): Pt | null {
  const dx = b[0] - a[0], dy = b[1] - a[1]
  const L = Math.hypot(dx, dy)
  if (L < 0.01) return null
  const along = (p: Pt) => ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L
  const off = (p: Pt) => Math.abs((p[0] - a[0]) * dy - (p[1] - a[1]) * dx) / L
  const p: Pt = [d.x1, d.y1], q: Pt = [d.x2, d.y2]
  if (off(p) > 0.05 || off(q) > 0.05) return null
  const s0 = Math.max(0, Math.min(along(p), along(q))), s1 = Math.min(L, Math.max(along(p), along(q)))
  return s1 - s0 > 0.05 ? [s0, s1] : null
}

/**
 * The walls to build: every room side (a side two rooms share counts once) plus the walls you drew, with a gap
 * where each door is.
 */
export function solidWalls(l: FloorLayout): [Pt, Pt][] {
  const rows = new Map<number, Pt[]>(), cols = new Map<number, Pt[]>()
  const put = (m: Map<number, Pt[]>, k: number, r: Pt) => m.set(r3(k), [...(m.get(r3(k)) ?? []), r])
  for (const r of l.rooms) {
    put(rows, r.y, [r.x, r.x + r.width]); put(rows, r.y + r.depth, [r.x, r.x + r.width])
    put(cols, r.x, [r.y, r.y + r.depth]); put(cols, r.x + r.width, [r.y, r.y + r.depth])
  }
  const whole: [Pt, Pt][] = []
  rows.forEach((rs, y) => mergeRanges(rs).forEach(([a, b]) => whole.push([[a, y], [b, y]])))
  cols.forEach((rs, x) => mergeRanges(rs).forEach(([a, b]) => whole.push([[x, a], [x, b]])))
  for (const w of l.walls) whole.push([[w.x1, w.y1], [w.x2, w.y2]])
  const out: [Pt, Pt][] = []
  for (const seg of whole) {
    const [a, b] = seg
    const L = Math.hypot(b[0] - a[0], b[1] - a[1])
    if (L < 0.05) continue
    const gaps = mergeRanges((l.doors ?? []).map((d) => doorSpan(seg, d)).filter((g): g is Pt => g !== null))
    const at = (s: number): Pt => [r3(a[0] + ((b[0] - a[0]) * s) / L), r3(a[1] + ((b[1] - a[1]) * s) / L)]
    let from = 0
    for (const [g0, g1] of gaps) {
      if (g0 - from > 0.05) out.push([at(from), at(g0)])
      from = Math.max(from, g1)
    }
    if (L - from > 0.05) out.push([at(from), at(L)])
  }
  return out
}

/**
 * A door on the wall nearest `a` (within `reach` metres). With `b` (where you let go after dragging along the
 * wall) the door runs from a to b; otherwise it is `width` metres wide, centred where you clicked.
 */
export function placeDoor(l: FloorLayout, a: Pt, b: Pt | null = null, width = DOOR_WIDTH, reach = 0.75): Door | null {
  let best: { seg: [Pt, Pt]; d: number } | null = null
  for (const seg of wallSegments(l)) {
    const at = nearestOn(seg, a)
    const d = Math.hypot(at[0] - a[0], at[1] - a[1])
    if (!best || d < best.d) best = { seg, d }
  }
  if (!best || best.d > reach) return null
  const [p, q] = best.seg
  const L = Math.hypot(q[0] - p[0], q[1] - p[1])
  if (L < 0.3) return null
  const along = (c: Pt) => Math.max(0, Math.min(L, ((c[0] - p[0]) * (q[0] - p[0]) + (c[1] - p[1]) * (q[1] - p[1])) / L))
  const step = (v: number) => Math.max(0, Math.min(L, Math.round(v * 20) / 20)) // ends land on 5 cm
  let s0 = step(along(a)), s1 = b ? step(along(b)) : s0
  if (Math.abs(s1 - s0) < 0.3) {
    const w = Math.min(width, L)
    s0 = Math.max(0, Math.min(L - w, step(s0 - w / 2)))
    s1 = s0 + w
  }
  const pt = (s: number): Pt => [r3(p[0] + ((q[0] - p[0]) * s) / L), r3(p[1] + ((q[1] - p[1]) * s) / L)]
  const [x1, y1] = pt(Math.min(s0, s1)), [x2, y2] = pt(Math.max(s0, s1))
  return { x1, y1, x2, y2 }
}

function nearestOn([a, b]: [Pt, Pt], p: Pt): Pt {
  const dx = b[0] - a[0], dy = b[1] - a[1]
  const len2 = dx * dx + dy * dy
  const t = len2 ? Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / len2)) : 0
  return [a[0] + t * dx, a[1] + t * dy]
}

export function roomAt(l: FloorLayout, [x, y]: Pt): Room | null {
  return l.rooms.find((r) => x >= r.x && x <= r.x + r.width && y >= r.y && y <= r.y + r.depth) ?? null
}

/**
 * Where a camera clicked at `p` is mounted: on the nearest wall when one is within `reach` metres, facing away
 * from the wall towards where you clicked; otherwise where you clicked, facing the middle of its room.
 */
export function mountCamera(l: FloorLayout, p: Pt, reach = 0.75): { x: number; y: number; heading: number; onWall: boolean } {
  let best: { at: Pt; seg: [Pt, Pt]; d: number } | null = null
  for (const seg of wallSegments(l)) {
    const at = nearestOn(seg, p)
    const d = Math.hypot(at[0] - p[0], at[1] - p[1])
    if (!best || d < best.d) best = { at, seg, d }
  }
  const room = roomAt(l, p)
  const centre: Pt = room ? [room.x + room.width / 2, room.y + room.depth / 2] : p
  const deg = (dx: number, dy: number) => Math.round((Math.atan2(dy, dx) * 180) / Math.PI)
  if (best && best.d <= reach) {
    const [a, b] = best.seg
    let nx = -(b[1] - a[1]), ny = b[0] - a[0] // a normal to the wall
    const towards: Pt = best.d > 0.01 ? [p[0] - best.at[0], p[1] - best.at[1]] : [centre[0] - best.at[0], centre[1] - best.at[1]]
    if (nx * towards[0] + ny * towards[1] < 0) { nx = -nx; ny = -ny }
    return { x: r3(best.at[0]), y: r3(best.at[1]), heading: deg(nx, ny), onWall: true }
  }
  const h = Math.hypot(centre[0] - p[0], centre[1] - p[1]) > 0.1 ? deg(centre[0] - p[0], centre[1] - p[1]) : 0
  return { x: r3(p[0]), y: r3(p[1]), heading: h, onWall: false }
}

/**
 * A pencil point: rounded to 10 cm, pulled onto a nearby room corner or wall end, and (while drawing from
 * `from`) kept straight when the line is within 8° of horizontal or vertical.
 */
export function snapPoint(l: FloorLayout, p: Pt, from?: Pt | null): Pt {
  const ends = wallSegments(l).flat()
  const near = ends.find((e) => Math.hypot(e[0] - p[0], e[1] - p[1]) <= 0.3)
  if (near) return [r3(near[0]), r3(near[1])]
  let [x, y] = [Math.round(p[0] * 10) / 10, Math.round(p[1] * 10) / 10]
  if (from) {
    const a = Math.abs((Math.atan2(y - from[1], x - from[0]) * 180) / Math.PI)
    if (a < 8 || a > 172) y = from[1]
    else if (Math.abs(a - 90) < 8) x = from[0]
  }
  return [r3(Math.max(0, x)), r3(Math.max(0, y))]
}
