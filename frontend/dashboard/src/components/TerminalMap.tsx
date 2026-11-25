import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { Spatial } from '../api/types'
import { PLANNED_CAMERAS, UNITS_PER_METRE as U, ZONES, type ZoneKind } from '../config/terminal'
import { tokens } from '../theme/tokens'
import { CctvGlyph } from './CctvIcon'
import { cameraPose, type CameraTone, TONE_COLOUR, TONE_LABEL } from './cctv'

const ZONE_TINT: Record<ZoneKind, string> = {
  landside: 'rgba(56, 189, 248, 0.05)',
  security: 'rgba(56, 189, 248, 0.08)',
  airside: 'rgba(56, 189, 248, 0.05)',
  gates: 'rgba(148, 163, 184, 0.05)',
  arrivals: 'rgba(148, 163, 184, 0.04)',
}

const poly = (pts: [number, number][]) => pts.map(([x, y]) => `${(x * U).toFixed(1)},${(y * U).toFixed(1)}`).join(' ')

/**
 * Plan view of the simulated terminal: zones, planned camera positions, and, from calibrated cameras, what each
 * real camera covers, live people positions (with short trails) and where people spent time (density).
 */
export function TerminalMap({ live, cameraName, onCamera, toneOf }: {
  live?: Spatial | null
  cameraName?: (id: string) => string
  toneOf?: (id: string) => CameraTone // green live, amber off, red failed
  onCamera?: (id: string) => void // open that camera (calibrated cameras only: planned ones are not real)
}) {
  const maxDensity = Math.max(1, ...(live?.density.map((d) => d.person_seconds) ?? [1]))
  return (
    <Box sx={{ position: 'relative' }}>
      <Box component="svg" viewBox="0 0 1000 520" role="img" aria-label="Terminal map with zones and planned camera positions"
        sx={{ display: 'block', width: '100%', height: 'auto', fontFamily: tokens.fontSans }}>
        <defs>
          <pattern id="grid" width="20" height="20" patternUnits="userSpaceOnUse">
            <path d="M20 0H0V20" fill="none" stroke="rgba(148,163,184,0.06)" strokeWidth="1" />
          </pattern>
        </defs>
        <rect width="1000" height="520" fill="url(#grid)" />
        {/* airside corridor joining the piers to the plaza and the plaza to security */}
        <path d="M255 140V185M745 140V185M460 290V330" stroke={tokens.borderStrong} strokeWidth="14" strokeLinecap="round" opacity="0.35" />
        <text x="20" y="318" fill={tokens.textFaint} fontSize="10" letterSpacing="2">LANDSIDE</text>
        <text x="20" y="178" fill={tokens.textFaint} fontSize="10" letterSpacing="2">AIRSIDE</text>
        <line x1="20" y1="310" x2="980" y2="310" stroke={tokens.border} strokeDasharray="4 6" />
        {ZONES.map((z) => (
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
        {live?.cameras.map((c) => {
          if (c.coverage.length < 3) return null
          const cx = c.coverage.reduce((a, p) => a + p[0], 0) / c.coverage.length
          const cy = c.coverage.reduce((a, p) => a + p[1], 0) / c.coverage.length
          const name = cameraName?.(c.camera_id) ?? c.camera_id
          const tone = toneOf?.(c.camera_id) ?? 'live'
          const pose = cameraPose(c.coverage)
          return (
            <g key={c.camera_id} onClick={onCamera ? () => onCamera(c.camera_id) : undefined}
              style={{ cursor: onCamera ? 'pointer' : 'default' }} role={onCamera ? 'link' : undefined} aria-label={`Open ${name}`}>
              <polygon points={poly(c.coverage)} fill={tokens.accentSoft} stroke={tokens.accent} strokeOpacity={0.5} strokeDasharray="4 4" />
              <text x={cx * U} y={cy * U} textAnchor="middle" fill={tokens.accent} fontSize="12" fontWeight="600"
                fontFamily={tokens.fontMono} style={{ textDecoration: onCamera ? 'underline' : 'none' }}>{name}</text>
              {pose && (
                <g transform={`translate(${pose.x * U} ${pose.y * U})`}>
                  <CctvGlyph tone={tone} heading={pose.heading} scale={0.85} />
                </g>
              )}
              <title>{`${name} · ${TONE_LABEL[tone].toLowerCase()} · calibrated${onCamera ? ' · click to open the camera' : ''}`}</title>
            </g>
          )
        })}
        {live?.people.map((p) => (
          <g key={p.id}>
            {p.trail.length > 1 && <polyline points={poly(p.trail)} fill="none" stroke={tokens.accent} strokeOpacity={0.45} strokeWidth="2" />}
            <circle cx={p.x * U} cy={p.y * U} r="6" fill={tokens.accent} stroke={tokens.surface} strokeWidth="2">
              <title>{`${p.id} · seen by ${p.cameras.map((c) => cameraName?.(c) ?? c).join(', ')}`}</title>
            </circle>
          </g>
        ))}
        {PLANNED_CAMERAS.map((c) => (
          <g key={c.id} transform={`translate(${c.x} ${c.y})`}>
            <title>{`${c.id} · planned position in the simulated terminal, not a real camera. Calibrate a real camera in 3D Spatial View to place it here.`}</title>
            {/* field-of-view wedge */}
            <path d="M0 0L34 -14A36 36 0 0 1 34 14Z" transform={`rotate(${c.heading})`} fill="rgba(148,163,184,0.08)" />
            <CctvGlyph tone="planned" heading={c.heading} scale={0.7} />
            <text y="-14" textAnchor="middle" fill={tokens.textMuted} fontSize="10" fontFamily={tokens.fontMono}>{c.id}</text>
          </g>
        ))}
      </Box>
      <Box sx={{ display: 'flex', gap: 2.5, flexWrap: 'wrap', px: 2, py: 1.25, borderTop: 1, borderColor: 'divider' }}>
        {[
          ...(['live', 'inactive', 'failed', 'planned'] as CameraTone[]).map((t) => ({ c: TONE_COLOUR[t], t: TONE_LABEL[t] })),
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
