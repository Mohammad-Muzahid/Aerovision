import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { Spatial } from '../api/types'
import { TERMINAL_PLAN, type FloorPlan } from '../config/floorPlan'
import type { ZoneKind } from '../config/terminal'
import { tokens } from '../theme/tokens'
import { CctvGlyph } from './CctvIcon'
import { type CameraTone, placeCameras, TONE_COLOUR, TONE_LABEL } from './cctv'

const ZONE_TINT: Record<ZoneKind, string> = {
  landside: 'rgba(56, 189, 248, 0.05)',
  security: 'rgba(56, 189, 248, 0.08)',
  airside: 'rgba(56, 189, 248, 0.05)',
  gates: 'rgba(148, 163, 184, 0.05)',
  arrivals: 'rgba(148, 163, 184, 0.04)',
}


/**
 * Plan view of the simulated terminal: zones, planned camera positions, and, from calibrated cameras, what each
 * real camera covers, live people positions (with short trails) and where people spent time (density).
 */
export function TerminalMap({ live, cameraName, onCamera, toneOf, plan = TERMINAL_PLAN }: {
  live?: Spatial | null
  plan?: FloorPlan // the simulated terminal, or your room
  cameraName?: (id: string) => string
  toneOf?: (id: string) => CameraTone // green live, amber off, red failed
  onCamera?: (id: string) => void // open that camera (calibrated cameras only: planned ones are not real)
}) {
  const U = plan.U
  const poly = (pts: [number, number][]) => pts.map(([x, y]) => `${(x * U).toFixed(1)},${(y * U).toFixed(1)}`).join(' ')
  const gridStep = plan.grid * U
  const terminal = plan.kind === 'terminal'
  const maxDensity = Math.max(1, ...(live?.density.map((d) => d.person_seconds) ?? [1]))
  return (
    <Box sx={{ position: 'relative' }}>
      <Box component="svg" viewBox={`0 0 ${plan.viewW} ${plan.viewH}`} role="img" aria-label={terminal ? 'Terminal map with zones and planned camera positions' : 'Map of your room'}
        sx={{ display: 'block', width: '100%', height: 'auto', fontFamily: tokens.fontSans }}>
        <defs>
          <pattern id={`grid-${plan.kind}`} width={terminal ? 20 : gridStep} height={terminal ? 20 : gridStep} patternUnits="userSpaceOnUse">
            <path d={terminal ? 'M20 0H0V20' : `M${gridStep} 0H0V${gridStep}`} fill="none" stroke={`rgba(148,163,184,${terminal ? 0.06 : 0.12})`} strokeWidth="1" />
          </pattern>
        </defs>
        <rect width={plan.viewW} height={plan.viewH} fill={`url(#grid-${plan.kind})`} />
        {terminal && (
          <>
            {/* airside corridor joining the piers to the plaza and the plaza to security */}
            <path d="M255 140V185M745 140V185M460 290V330" stroke={tokens.borderStrong} strokeWidth="14" strokeLinecap="round" opacity="0.35" />
            <text x="20" y="318" fill={tokens.textFaint} fontSize="10" letterSpacing="2">LANDSIDE</text>
            <text x="20" y="178" fill={tokens.textFaint} fontSize="10" letterSpacing="2">AIRSIDE</text>
            <line x1="20" y1="310" x2="980" y2="310" stroke={tokens.border} strokeDasharray="4 6" />
          </>
        )}
        {!terminal && <text x={plan.viewW - 6} y={plan.viewH - 6} textAnchor="end" fill={tokens.textFaint} fontSize="11">grid 1 m</text>}
        {plan.zones.map((z) => (
          <g key={z.id}>
            <rect x={z.x} y={z.y} width={z.w} height={z.h} rx="6" fill={ZONE_TINT[z.kind]} stroke={tokens.borderStrong} />
            <text x={z.x + 12} y={z.y + 20} fill={tokens.textMuted} fontSize="12" fontWeight="600">{z.name}</text>
            {z.kind === 'gates' && Array.from({ length: 10 }, (_, i) => (
              <rect key={i} x={z.x + 14 + i * 41} y={z.y - 22} width="26" height="22" rx="3" fill="none" stroke={tokens.border} />
            ))}
          </g>
        ))}
        {live?.density.map((d) => (
          <rect key={`${d.col}-${d.row}`} x={d.col * live.cell * U} y={d.row * live.cell * U} width={live.cell * U}
            height={live.cell * U} fill={tokens.status.warning} opacity={0.08 + 0.5 * (d.person_seconds / maxDensity)}>
            <title>{`${Math.round(d.person_seconds)} person-seconds in the last ${Math.round(live.window_seconds / 60)} min`}</title>
          </rect>
        ))}
        {/* what each calibrated camera really sees */}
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
        {placeCameras(plan.planned, live?.cameras ?? [], U, (id) => cameraName?.(id) ?? id, plan.kind === 'room' ? [plan.width, plan.height] : undefined).map((c) => {
          const tone: CameraTone = c.real ? (toneOf?.(c.real) ?? 'live') : 'planned'
          const open = c.real && onCamera ? () => onCamera(c.real!) : undefined
          return (
            <g key={c.key} transform={`translate(${c.x * U} ${c.y * U})`} onClick={open} style={{ cursor: open ? 'pointer' : 'default' }}
              role={open ? 'link' : undefined} aria-label={open ? `Open ${c.label}` : undefined}>
              <title>{c.real ? `${c.label} · ${TONE_LABEL[tone].toLowerCase()}${open ? ' · click to open the camera' : ''}`
                : `${c.key} · planned position in the simulated terminal, not a real camera. Calibrate a real camera in 3D Spatial View to place it here.`}</title>
              {/* field-of-view wedge */}
              <path d="M0 0L34 -14A36 36 0 0 1 34 14Z" transform={`rotate(${c.heading})`} fill={c.real ? TONE_COLOUR[tone] : 'rgba(148,163,184,1)'} fillOpacity={c.real ? 0.18 : 0.08} />
              <CctvGlyph tone={tone} heading={c.heading} scale={c.real ? 0.85 : 0.7} />
              <text y="-15" textAnchor="middle" fill={c.real ? tokens.text : tokens.textMuted} fontSize={c.real ? 11 : 10} fontWeight={c.real ? 600 : 400}
                fontFamily={tokens.fontMono} style={{ textDecoration: open ? 'underline' : 'none' }}>{c.label}</text>
            </g>
          )
        })}
      </Box>
      <Box sx={{ display: 'flex', gap: 2.5, flexWrap: 'wrap', px: 2, py: 1.25, borderTop: 1, borderColor: 'divider' }}>
        {[
          ...((terminal ? ['live', 'inactive', 'failed', 'planned'] : ['live', 'inactive', 'failed']) as CameraTone[]).map((t) => ({ c: TONE_COLOUR[t], t: TONE_LABEL[t] })),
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
