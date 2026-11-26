import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { Spatial } from '../api/types'
import type { FloorPlan } from '../config/floorPlan'
import { tokens } from '../theme/tokens'
import { CctvGlyph } from './CctvIcon'
import { type CameraTone, placeCameras, TONE_COLOUR, TONE_LABEL } from './cctv'

const ROOM_FILL = 'rgba(56, 189, 248, 0.05)'
export const WALL_COLOUR = '#8aa0bf'

/** The plan itself, in map units: grid, rooms (with name and size) and the walls you drew. */
export function PlanShapes({ plan, selectedRoom, selectedWall, onRoom, onWall }: {
  plan: FloorPlan; selectedRoom?: string | null; selectedWall?: number | null
  onRoom?: (id: string) => void; onWall?: (i: number) => void
}) {
  const U = plan.U
  const step = plan.grid * U
  return (
    <g>
      {Array.from({ length: Math.floor(plan.width / plan.grid) + 1 }, (_, i) => (
        <line key={`v${i}`} x1={i * step} x2={i * step} y1={0} y2={plan.viewH} stroke="rgba(148,163,184,0.1)" />
      ))}
      {Array.from({ length: Math.floor(plan.height / plan.grid) + 1 }, (_, i) => (
        <line key={`h${i}`} y1={i * step} y2={i * step} x1={0} x2={plan.viewW} stroke="rgba(148,163,184,0.1)" />
      ))}
      {plan.rooms.map((r) => {
        const sel = r.id === selectedRoom
        return (
          <g key={r.id} onClick={onRoom ? (e) => { e.stopPropagation(); onRoom(r.id) } : undefined} style={{ cursor: onRoom ? 'pointer' : undefined }}>
            <rect x={r.x * U} y={r.y * U} width={r.width * U} height={r.depth * U} fill={sel ? tokens.accentSoft : ROOM_FILL}
              stroke={sel ? tokens.accent : WALL_COLOUR} strokeWidth={sel ? 3 : 2.5} />
            <text x={r.x * U + 10} y={r.y * U + 20} fill={tokens.textMuted} fontSize="12" fontWeight="600" style={{ pointerEvents: 'none' }}>{r.name}</text>
            <text x={r.x * U + 10} y={r.y * U + 35} fill={tokens.textFaint} fontSize="11" style={{ pointerEvents: 'none' }}>{r.width} m × {r.depth} m</text>
          </g>
        )
      })}
      {plan.walls.map((w, i) => (
        <g key={i} onClick={onWall ? (e) => { e.stopPropagation(); onWall(i) } : undefined} style={{ cursor: onWall ? 'pointer' : undefined }}>
          {onWall && <line x1={w.x1 * U} y1={w.y1 * U} x2={w.x2 * U} y2={w.y2 * U} stroke="transparent" strokeWidth={16} />}
          <line x1={w.x1 * U} y1={w.y1 * U} x2={w.x2 * U} y2={w.y2 * U} stroke={i === selectedWall ? tokens.accent : WALL_COLOUR}
            strokeWidth={i === selectedWall ? 6 : 5} strokeLinecap="round" />
        </g>
      ))}
      <text x={plan.viewW - 6} y={plan.viewH - 6} textAnchor="end" fill={tokens.textFaint} fontSize="11" style={{ pointerEvents: 'none' }}>grid {plan.grid} m</text>
    </g>
  )
}

/**
 * Plan view of your floor: rooms and walls, each camera where you placed it (or where its calibration puts
 * it), what each calibrated camera covers, live people positions (with short trails) and where people spent
 * time (density).
 */
export function FloorMapView({ live, cameraName, onCamera, toneOf, plan }: {
  live?: Spatial | null
  plan: FloorPlan
  cameraName?: (id: string) => string
  toneOf?: (id: string) => CameraTone // green live, amber off, red failed
  onCamera?: (id: string) => void
}) {
  const U = plan.U
  const poly = (pts: [number, number][]) => pts.map(([x, y]) => `${(x * U).toFixed(1)},${(y * U).toFixed(1)}`).join(' ')
  const maxDensity = Math.max(1, ...(live?.density.map((d) => d.person_seconds) ?? [1]))
  const k = Math.max(0.6, Math.min(1, plan.U / 60)) // icons shrink a little on a large floor
  return (
    <Box sx={{ position: 'relative' }}>
      <Box component="svg" viewBox={`-20 -20 ${plan.viewW + 40} ${plan.viewH + 40}`} role="img" aria-label="Map of your floor plan"
        sx={{ display: 'block', width: '100%', height: 'auto', fontFamily: tokens.fontSans }}>
        <PlanShapes plan={plan} />
        {live?.density.map((d) => (
          <rect key={`${d.col}-${d.row}`} x={d.col * live.cell * U} y={d.row * live.cell * U} width={live.cell * U}
            height={live.cell * U} fill={tokens.status.warning} opacity={0.08 + 0.5 * (d.person_seconds / maxDensity)}>
            <title>{`${Math.round(d.person_seconds)} person-seconds in the last ${Math.round(live.window_seconds / 60)} min`}</title>
          </rect>
        ))}
        {live?.cameras.map((c) => c.coverage.length > 2 && (
          <polygon key={c.camera_id} points={poly(c.coverage)} fill={tokens.accentSoft} stroke={tokens.accent} strokeOpacity={0.5}
            strokeDasharray="4 4" onClick={onCamera ? () => onCamera(c.camera_id) : undefined} style={{ cursor: onCamera ? 'pointer' : 'default' }}>
            <title>{`${cameraName?.(c.camera_id) ?? c.camera_id} · coverage`}</title>
          </polygon>
        ))}
        {live?.people.map((p) => (
          <g key={p.id}>
            {p.trail.length > 1 && <polyline points={poly(p.trail)} fill="none" stroke={tokens.accent} strokeOpacity={0.45} strokeWidth="2" />}
            <circle cx={p.x * U} cy={p.y * U} r="6" fill={tokens.accent} stroke={tokens.surface} strokeWidth="2">
              <title>{`${p.id} · seen by ${p.cameras.map((c) => cameraName?.(c) ?? c).join(', ')}`}</title>
            </circle>
          </g>
        ))}
        {placeCameras(plan.cameras, live?.cameras ?? [], (id) => cameraName?.(id) ?? id, [plan.width, plan.height]).map((c) => {
          const tone: CameraTone = toneOf?.(c.real) ?? 'live'
          const open = onCamera ? () => onCamera(c.real) : undefined
          return (
            <g key={c.key} transform={`translate(${c.x * U} ${c.y * U})`} onClick={open} style={{ cursor: open ? 'pointer' : 'default' }}
              role={open ? 'link' : undefined} aria-label={open ? `Open ${c.label}` : undefined}>
              <title>{`${c.label} · ${TONE_LABEL[tone].toLowerCase()}${c.pinned ? '' : ' · position estimated from its calibration'}${open ? ' · click to open the camera' : ''}`}</title>
              <path d="M0 0L34 -14A36 36 0 0 1 34 14Z" transform={`rotate(${c.heading}) scale(${k})`} fill={TONE_COLOUR[tone]} fillOpacity={0.18} />
              <CctvGlyph tone={tone} heading={c.heading} scale={0.85 * k} />
              <text y={-15 * k - 2} textAnchor="middle" fill={tokens.text} fontSize={11} fontWeight={600}
                fontFamily={tokens.fontMono} style={{ textDecoration: open ? 'underline' : 'none' }}>{c.label}</text>
            </g>
          )
        })}
      </Box>
      <Box sx={{ display: 'flex', gap: 2.5, flexWrap: 'wrap', px: 2, py: 1.25, borderTop: 1, borderColor: 'divider' }}>
        {[
          ...(['live', 'inactive', 'failed'] as CameraTone[]).map((t) => ({ c: TONE_COLOUR[t], t: TONE_LABEL[t] })),
          { c: tokens.accentSoft, t: 'Calibrated camera coverage' },
          { c: tokens.accent, t: 'Person, live' },
          { c: tokens.status.warning, t: 'Time spent (last 5 min)' },
        ].map((l) => (
          <Box key={l.t} sx={{ display: 'flex', alignItems: 'center', gap: 0.75 }}>
            <Box sx={{ width: 8, height: 8, borderRadius: '50%', bgcolor: l.c }} />
            <Typography variant="caption" color="text.secondary">{l.t}</Typography>
          </Box>
        ))}
      </Box>
    </Box>
  )
}
