import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import IconButton from '@mui/material/IconButton'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import AddHomeOutlined from '@mui/icons-material/AddHomeOutlined'
import DoorFrontOutlined from '@mui/icons-material/DoorFrontOutlined'
import EditOutlined from '@mui/icons-material/EditOutlined'
import NearMeOutlined from '@mui/icons-material/NearMeOutlined'
import RotateLeft from '@mui/icons-material/RotateLeft'
import RotateRight from '@mui/icons-material/RotateRight'
import UndoOutlined from '@mui/icons-material/UndoOutlined'
import VideocamOutlined from '@mui/icons-material/VideocamOutlined'
import { useEffect, useMemo, useState } from 'react'
import { api } from '../api/client'
import type { Camera } from '../api/types'
import {
  addRoom, type Door, type FloorLayout, type FloorPlan, mountCamera, overlapping, placeDoor, planFrom, type Pt, type Side, snapPoint,
} from '../config/floorPlan'
import { tokens } from '../theme/tokens'
import { CctvGlyph } from './CctvIcon'
import { cameraTone, offWall, TONE_COLOUR } from './cctv'
import { DOOR_COLOUR, PlanShapes, WALL_COLOUR } from './FloorMapView'

type Tool = 'select' | 'wall' | 'door' | 'camera'
type Selection = { kind: 'room'; id: string } | { kind: 'wall'; i: number } | { kind: 'door'; i: number } | { kind: 'camera'; id: string } | null

const SIDES: { v: Side; label: string }[] = [
  { v: 'right', label: 'Right of it' }, { v: 'left', label: 'Left of it' },
  { v: 'front', label: 'In front (below on the map)' }, { v: 'behind', label: 'Behind (above on the map)' },
]
const HINT: Record<Tool, string> = {
  select: 'Click a room, wall, door or camera to change or remove it.',
  wall: 'Pencil: click where a wall starts, then where it ends. Keep clicking to draw the next wall from there; press Esc or double-click to stop. Points snap to 10 cm, to room corners and to straight lines.',
  door: 'Door: click on a wall for a 0.9 m door, or press on a wall and drag along it to draw a door of any width. Room sides count as walls.',
  camera: 'Click where the camera is mounted. Near a wall it snaps onto the wall, facing into the room; turn it with the rotate buttons.',
}
const len = (a: Pt, b: Pt) => Math.hypot(b[0] - a[0], b[1] - a[1])

function AddRoomDialog({ layout, onClose, onAdd }: {
  layout: FloorLayout; onClose: () => void; onAdd: (l: FloorLayout, shift: Pt) => void
}) {
  const [name, setName] = useState(`Room ${layout.rooms.length + 1}`)
  const [nextTo, setNextTo] = useState(layout.rooms[0].id) // around your first room unless you choose another
  const [side, setSide] = useState<Side>('right')
  const [width, setWidth] = useState(4)
  const [depth, setDepth] = useState(4)
  const [error, setError] = useState<string | null>(null)
  const add = () => {
    const out = addRoom(layout, nextTo, side, width, depth, name)
    if ('error' in out) setError(out.error)
    else onAdd(out.layout, out.shift)
  }
  return (
    <Dialog open onClose={onClose} maxWidth="xs" fullWidth>
      <DialogTitle>Add a room</DialogTitle>
      <DialogContent sx={{ display: 'grid', gap: 2, pt: '8px !important' }}>
        <TextField label="Name" value={name} onChange={(e) => setName(e.target.value)} slotProps={{ htmlInput: { maxLength: 60 } }} />
        <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: '1fr 1fr' }}>
          <TextField type="number" label="Width (m)" value={width} onChange={(e) => setWidth(Number(e.target.value))} slotProps={{ htmlInput: { min: 1, max: 60, step: 0.1 } }} />
          <TextField type="number" label="Depth (m)" value={depth} onChange={(e) => setDepth(Number(e.target.value))} slotProps={{ htmlInput: { min: 1, max: 60, step: 0.1 } }} />
        </Box>
        <TextField select label="Next to" value={nextTo} onChange={(e) => setNextTo(e.target.value)}>
          {layout.rooms.map((r) => <MenuItem key={r.id} value={r.id}>{r.name} · {r.width} m × {r.depth} m</MenuItem>)}
        </TextField>
        <TextField select label="Side" value={side} onChange={(e) => setSide(e.target.value as Side)}
          helperText="Lined up with that room's top edge (right, left) or left edge (front, behind). Width runs left to right on the map.">
          {SIDES.map((s) => <MenuItem key={s.v} value={s.v}>{s.label}</MenuItem>)}
        </TextField>
        {error && <Alert severity="error">{error}</Alert>}
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" onClick={add}>Add room</Button>
      </DialogActions>
    </Dialog>
  )
}

/**
 * Draws your floor plan: add rooms beside the ones you have, draw walls with the pencil, and place each camera
 * where it is mounted. Changes stay in this editor until you press Save.
 */
export function FloorEditor({ saved, cameras, onSaved }: { saved: FloorLayout; cameras: Camera[]; onSaved: () => void }) {
  const [draft, setDraft] = useState<FloorLayout>(saved)
  const [history, setHistory] = useState<{ draft: FloorLayout; shift: Pt }[]>([])
  const [shift, setShift] = useState<Pt>([0, 0])
  const [tool, setTool] = useState<Tool>('select')
  const [sel, setSel] = useState<Selection>(null)
  const [from, setFrom] = useState<Pt | null>(null) // pencil: where the wall being drawn starts
  const [hover, setHover] = useState<Pt | null>(null)
  const [doorFrom, setDoorFrom] = useState<Pt | null>(null) // door tool: where you pressed on the wall
  const [placing, setPlacing] = useState<string>(cameras[0]?.id ?? '')
  const [adding, setAdding] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const plan: FloorPlan = useMemo(() => planFrom(draft), [draft])
  const U = plan.U
  const dirty = JSON.stringify(draft) !== JSON.stringify(saved) || shift[0] !== 0 || shift[1] !== 0
  const name = (id: string) => cameras.find((c) => c.id === id)?.name ?? id
  const placed = new Set(draft.cameras.map((c) => c.camera_id))
  const chosen = placing || cameras[0]?.id || ''

  const change = (next: FloorLayout, moved: Pt = [0, 0]) => {
    setHistory((h) => [...h.slice(-49), { draft, shift }])
    setDraft(next)
    setShift([shift[0] + moved[0], shift[1] + moved[1]])
    setError(null)
  }
  const undo = () => {
    const prev = history[history.length - 1]
    if (!prev) return
    setHistory((h) => h.slice(0, -1))
    setDraft(prev.draft)
    setShift(prev.shift)
    setSel(null)
    setFrom(null)
  }
  const stopDrawing = () => { setFrom(null); setHover(null); setDoorFrom(null) }

  const toMetres = (e: React.MouseEvent<SVGSVGElement>): Pt | null => {
    const svg = e.currentTarget
    const m = svg.getScreenCTM()
    if (!m) return null
    const p = svg.createSVGPoint()
    p.x = e.clientX
    p.y = e.clientY
    const { x, y } = p.matrixTransform(m.inverse())
    return [x / U, y / U]
  }
  const onClick = (e: React.MouseEvent<SVGSVGElement>) => {
    const p = toMetres(e)
    if (!p) return
    if (tool === 'select') { setSel(null); return }
    if (tool === 'door') return // placed on mouse up
    if (tool === 'wall') {
      const at = snapPoint(draft, p, from)
      if (!from) { setFrom(at); return }
      if (len(from, at) < 0.1) return
      change({ ...draft, walls: [...draft.walls, { x1: from[0], y1: from[1], x2: at[0], y2: at[1] }] })
      setFrom(at)
      return
    }
    if (!chosen) return
    const m = mountCamera(draft, [Math.max(0, p[0]), Math.max(0, p[1])])
    const pin = { camera_id: chosen, x: Math.max(0, m.x), y: Math.max(0, m.y), heading: m.heading }
    change({ ...draft, cameras: [...draft.cameras.filter((c) => c.camera_id !== chosen), pin] })
    setSel({ kind: 'camera', id: chosen })
    const next = cameras.find((c) => c.id !== chosen && !placed.has(c.id))
    if (next) setPlacing(next.id)
  }
  const onMove = (e: React.MouseEvent<SVGSVGElement>) => {
    if (tool === 'door') { setHover(toMetres(e)); return }
    if (tool !== 'wall' || !from) return
    const p = toMetres(e)
    if (p) setHover(snapPoint(draft, p, from))
  }
  const onDown = (e: React.MouseEvent<SVGSVGElement>) => {
    if (tool !== 'door' || e.button !== 0) return
    const p = toMetres(e)
    if (!p) return
    if (!placeDoor(draft, p)) { setError('Click on or next to a wall (a room side or a wall you drew) to put a door there'); return }
    setDoorFrom(p)
  }
  const onUp = (e: React.MouseEvent<SVGSVGElement>) => {
    if (tool !== 'door' || !doorFrom) return
    const d = placeDoor(draft, doorFrom, toMetres(e))
    setDoorFrom(null)
    if (!d) return
    change({ ...draft, doors: [...draft.doors, d] })
    setSel({ kind: 'door', i: draft.doors.length })
  }
  // what the door tool would place now: while dragging, from the press to the pointer; otherwise a 0.9 m door
  const ghost: Door | null = tool === 'door' && hover ? placeDoor(draft, doorFrom ?? hover, doorFrom ? hover : null) : null

  const remove = () => {
    if (!sel) return
    if (sel.kind === 'wall') change({ ...draft, walls: draft.walls.filter((_, i) => i !== sel.i) })
    if (sel.kind === 'door') change({ ...draft, doors: draft.doors.filter((_, i) => i !== sel.i) })
    if (sel.kind === 'camera') change({ ...draft, cameras: draft.cameras.filter((c) => c.camera_id !== sel.id) })
    if (sel.kind === 'room') {
      if (draft.rooms.length === 1) { setError('Keep at least one room'); return }
      change({ ...draft, rooms: draft.rooms.filter((r) => r.id !== sel.id) })
    }
    setSel(null)
  }
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement
      if (e.key === 'Escape') { stopDrawing(); setSel(null) }
      if ((e.key === 'Delete' || e.key === 'Backspace') && !typing && sel) { e.preventDefault(); remove() }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  })

  const turn = (by: number) => {
    if (sel?.kind !== 'camera') return
    change({ ...draft, cameras: draft.cameras.map((c) => (c.camera_id === sel.id ? { ...c, heading: (((c.heading + by) % 360) + 360) % 360 } : c)) })
  }
  const editRoom = (id: string, patch: Partial<{ name: string; width: number; depth: number }>) => {
    const next = { ...draft, rooms: draft.rooms.map((r) => (r.id === id ? { ...r, ...patch } : r)) }
    const clash = overlapping(next, id)
    if (clash) { setError(`That size would overlap ${clash.name}`); return }
    change(next)
  }
  const resizeDoor = (i: number, w: number) => {
    const d = draft.doors[i]
    const L = Math.hypot(d.x2 - d.x1, d.y2 - d.y1)
    const [cx, cy, ux, uy] = [(d.x1 + d.x2) / 2, (d.y1 + d.y2) / 2, (d.x2 - d.x1) / L, (d.y2 - d.y1) / L]
    const r = (v: number) => Math.max(0, Math.round(v * 1000) / 1000)
    const next = { x1: r(cx - (ux * w) / 2), y1: r(cy - (uy * w) / 2), x2: r(cx + (ux * w) / 2), y2: r(cy + (uy * w) / 2) }
    change({ ...draft, doors: draft.doors.map((x, j) => (j === i ? next : x)) })
  }
  const save = async () => {
    setBusy(true)
    setError(null)
    try {
      await api.saveLayout(draft, shift)
      setHistory([])
      setShift([0, 0])
      onSaved()
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setBusy(false)
    }
  }
  const discard = () => { setDraft(saved); setHistory([]); setShift([0, 0]); setSel(null); stopDrawing() }

  const room = sel?.kind === 'room' ? draft.rooms.find((r) => r.id === sel.id) : undefined
  const wall = sel?.kind === 'wall' ? draft.walls[sel.i] : undefined
  const door = sel?.kind === 'door' ? draft.doors[sel.i] : undefined
  const pin = sel?.kind === 'camera' ? draft.cameras.find((c) => c.camera_id === sel.id) : undefined

  return (
    <Box>
      <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap', px: 2, py: 1.25, borderBottom: 1, borderColor: 'divider' }}>
        <ToggleButtonGroup size="small" exclusive value={tool} aria-label="Tool"
          onChange={(_, v: Tool | null) => { if (v) { setTool(v); stopDrawing(); if (v !== 'select') setSel(null) } }}>
          <ToggleButton value="select" aria-label="Select" title="Select"><NearMeOutlined fontSize="small" /></ToggleButton>
          <ToggleButton value="wall" aria-label="Draw walls" title="Pencil: draw walls"><EditOutlined fontSize="small" /></ToggleButton>
          <ToggleButton value="door" aria-label="Doors" title="Door: click or drag on a wall"><DoorFrontOutlined fontSize="small" /></ToggleButton>
          <ToggleButton value="camera" aria-label="Place a camera" title="Place a camera"><VideocamOutlined fontSize="small" /></ToggleButton>
        </ToggleButtonGroup>
        {tool === 'camera' && (
          <TextField select size="small" label="Camera" value={chosen} onChange={(e) => setPlacing(e.target.value)} sx={{ minWidth: 170 }} disabled={!cameras.length}>
            {cameras.map((c) => <MenuItem key={c.id} value={c.id}>{c.name}{placed.has(c.id) ? ' · placed' : ''}</MenuItem>)}
          </TextField>
        )}
        <Button size="small" variant="outlined" startIcon={<AddHomeOutlined />} onClick={() => setAdding(true)}>Add room</Button>
        <Tooltip title="Undo"><span><IconButton size="small" onClick={undo} disabled={!history.length} aria-label="Undo"><UndoOutlined fontSize="small" /></IconButton></span></Tooltip>
        <Box sx={{ flex: 1 }} />
        {dirty && <Typography variant="caption" color="warning.main">Not saved</Typography>}
        <Button size="small" onClick={discard} disabled={!dirty || busy}>Discard</Button>
        <Button size="small" variant="contained" onClick={save} disabled={!dirty || busy}>{busy ? 'Saving…' : 'Save floor plan'}</Button>
      </Box>
      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', px: 2, pt: 1 }}>
        {tool === 'camera' && !cameras.length ? 'Add a camera on the Command Centre first.' : HINT[tool]}
      </Typography>
      {error && <Alert severity="error" sx={{ mx: 2, mt: 1 }} onClose={() => setError(null)}>{error}</Alert>}

      <Box sx={{ p: 2 }}>
        <Box component="svg" viewBox={`-20 -20 ${plan.viewW + 40} ${plan.viewH + 40}`} onClick={onClick} onMouseMove={onMove} onMouseDown={onDown} onMouseUp={onUp}
          onMouseLeave={() => { if (tool === 'door') { setHover(null); setDoorFrom(null) } }}
          onDoubleClick={stopDrawing} onContextMenu={(e) => { if (from) { e.preventDefault(); stopDrawing() } }}
          aria-label="Floor plan editor"
          sx={{ display: 'block', width: '100%', height: 'auto', maxHeight: 560, bgcolor: tokens.bg, borderRadius: 1, border: `1px solid ${tokens.border}`,
            cursor: tool === 'select' ? 'default' : 'crosshair', fontFamily: tokens.fontSans, userSelect: 'none' }}>
          <PlanShapes plan={plan} selectedRoom={room?.id} selectedWall={sel?.kind === 'wall' ? sel.i : null}
            onRoom={tool === 'select' ? (id) => setSel({ kind: 'room', id }) : undefined}
            onWall={tool === 'select' ? (i) => setSel({ kind: 'wall', i }) : undefined}
            selectedDoor={sel?.kind === 'door' ? sel.i : null} onDoor={tool === 'select' ? (i) => setSel({ kind: 'door', i }) : undefined} />
          {ghost && (
            <g style={{ pointerEvents: 'none' }}>
              <line x1={ghost.x1 * U} y1={ghost.y1 * U} x2={ghost.x2 * U} y2={ghost.y2 * U} stroke={DOOR_COLOUR} strokeWidth={8} strokeOpacity={doorFrom ? 0.9 : 0.45} strokeLinecap="round" />
              <text x={((ghost.x1 + ghost.x2) / 2) * U + 10} y={((ghost.y1 + ghost.y2) / 2) * U - 10} fill={tokens.text} fontSize="12" fontFamily={tokens.fontMono}>
                {Math.hypot(ghost.x2 - ghost.x1, ghost.y2 - ghost.y1).toFixed(2)} m
              </text>
            </g>
          )}
          {from && (
            <g style={{ pointerEvents: 'none' }}>
              {hover && len(from, hover) >= 0.05 && (
                <>
                  <line x1={from[0] * U} y1={from[1] * U} x2={hover[0] * U} y2={hover[1] * U} stroke={WALL_COLOUR} strokeWidth={5} strokeDasharray="8 6" strokeLinecap="round" />
                  <text x={((from[0] + hover[0]) / 2) * U + 8} y={((from[1] + hover[1]) / 2) * U - 8} fill={tokens.text} fontSize="12" fontFamily={tokens.fontMono}>
                    {len(from, hover).toFixed(1)} m
                  </text>
                </>
              )}
              <circle cx={from[0] * U} cy={from[1] * U} r={6} fill={tokens.accent} />
            </g>
          )}
          {draft.cameras.map((c) => {
            const tone = cameraTone(cameras.find((x) => x.id === c.camera_id))
            const selected = sel?.kind === 'camera' && sel.id === c.camera_id
            const [ox, oy] = offWall(c.heading, 11) // against the wall, on the side it faces
            return (
              <g key={c.camera_id} transform={`translate(${c.x * U + ox} ${c.y * U + oy})`}
                onClick={tool === 'select' ? (e) => { e.stopPropagation(); setSel({ kind: 'camera', id: c.camera_id }) } : undefined}
                style={{ cursor: tool === 'select' ? 'pointer' : undefined }}>
                <path d="M0 0L34 -14A36 36 0 0 1 34 14Z" transform={`rotate(${c.heading})`} fill={TONE_COLOUR[tone]} fillOpacity={0.2} />
                {selected && <circle r={17} fill="none" stroke={tokens.accent} strokeWidth={2} />}
                <CctvGlyph tone={tone} heading={c.heading} scale={0.85} />
                <text y={-17} textAnchor="middle" fill={tokens.text} fontSize={11} fontWeight={600} fontFamily={tokens.fontMono}>{name(c.camera_id)}</text>
              </g>
            )
          })}
        </Box>
      </Box>

      {sel && (
        <Box sx={{ display: 'flex', gap: 1.5, alignItems: 'center', flexWrap: 'wrap', px: 2, pb: 2 }}>
          {room && (
            <>
              <TextField key={`n-${room.id}`} size="small" label="Room name" defaultValue={room.name} sx={{ width: 180 }}
                onBlur={(e) => e.target.value.trim() && e.target.value !== room.name && editRoom(room.id, { name: e.target.value.trim() })}
                slotProps={{ htmlInput: { maxLength: 60 } }} />
              <TextField key={`w-${room.id}-${room.width}`} size="small" type="number" label="Width (m)" defaultValue={room.width} sx={{ width: 110 }}
                onBlur={(e) => { const v = Number(e.target.value); if (v >= 1 && v <= 60 && v !== room.width) editRoom(room.id, { width: v }) }}
                slotProps={{ htmlInput: { min: 1, max: 60, step: 0.1 } }} />
              <TextField key={`d-${room.id}-${room.depth}`} size="small" type="number" label="Depth (m)" defaultValue={room.depth} sx={{ width: 110 }}
                onBlur={(e) => { const v = Number(e.target.value); if (v >= 1 && v <= 60 && v !== room.depth) editRoom(room.id, { depth: v }) }}
                slotProps={{ htmlInput: { min: 1, max: 60, step: 0.1 } }} />
              <Typography variant="caption" color="text.secondary">Top-left corner at {room.x} m, {room.y} m</Typography>
              <Button size="small" color="error" onClick={remove} disabled={draft.rooms.length === 1}>Remove room</Button>
            </>
          )}
          {wall && (
            <>
              <Typography variant="body2">Wall · {len([wall.x1, wall.y1], [wall.x2, wall.y2]).toFixed(2)} m long</Typography>
              <Button size="small" color="error" onClick={remove}>Remove wall</Button>
            </>
          )}
          {door && sel?.kind === 'door' && (
            <>
              <Typography variant="body2">Door</Typography>
              <TextField key={`dw-${sel.i}-${door.x1}-${door.y1}-${door.x2}`} size="small" type="number" label="Width (m)" sx={{ width: 110 }}
                defaultValue={Math.round(Math.hypot(door.x2 - door.x1, door.y2 - door.y1) * 100) / 100}
                onBlur={(e) => { const v = Number(e.target.value); if (v >= 0.3 && v <= 20) resizeDoor(sel.i, v) }}
                slotProps={{ htmlInput: { min: 0.3, max: 20, step: 0.05 } }} />
              <Button size="small" color="error" onClick={remove}>Remove door</Button>
            </>
          )}
          {pin && (
            <>
              <Typography variant="body2" sx={{ fontWeight: 600 }}>{name(pin.camera_id)}</Typography>
              <Typography variant="caption" color="text.secondary">at {pin.x.toFixed(1)} m, {pin.y.toFixed(1)} m · facing {Math.round(pin.heading)}°</Typography>
              <Tooltip title="Turn left 15°"><IconButton size="small" onClick={() => turn(-15)} aria-label="Turn left"><RotateLeft fontSize="small" /></IconButton></Tooltip>
              <Tooltip title="Turn right 15°"><IconButton size="small" onClick={() => turn(15)} aria-label="Turn right"><RotateRight fontSize="small" /></IconButton></Tooltip>
              <Button size="small" color="error" onClick={remove}>Remove from map</Button>
            </>
          )}
        </Box>
      )}

      {adding && (
        <AddRoomDialog layout={draft} onClose={() => setAdding(false)}
          onAdd={(l, s) => { change(l, s); setAdding(false); setSel({ kind: 'room', id: l.rooms[l.rooms.length - 1].id }) }} />
      )}
    </Box>
  )
}
