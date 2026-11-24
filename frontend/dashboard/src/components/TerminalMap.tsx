import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { PLANNED_CAMERAS, ZONES, type ZoneKind } from '../config/terminal'
import { tokens } from '../theme/tokens'

const ZONE_TINT: Record<ZoneKind, string> = {
  landside: 'rgba(56, 189, 248, 0.05)',
  security: 'rgba(56, 189, 248, 0.08)',
  airside: 'rgba(56, 189, 248, 0.05)',
  gates: 'rgba(148, 163, 184, 0.05)',
  arrivals: 'rgba(148, 163, 184, 0.04)',
}

/**
 * Plan view of the simulated terminal: zones and the planned camera positions. Density, congestion and
 * alerts are drawn on top once the pipeline produces them (Phase 2); until then cameras show as not connected.
 */
export function TerminalMap() {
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
        {PLANNED_CAMERAS.map((c) => (
          <g key={c.id} transform={`translate(${c.x} ${c.y})`}>
            <title>{`${c.id} · not connected (cameras connect in Phase 2)`}</title>
            {/* field-of-view wedge */}
            <path d="M0 0L34 -14A36 36 0 0 1 34 14Z" transform={`rotate(${c.heading})`} fill="rgba(148,163,184,0.08)" />
            <circle r="7" fill={tokens.surfaceRaised} stroke={tokens.status.idle} strokeWidth="1.5" />
            <circle r="2.5" fill={tokens.status.idle} />
            <text y="-12" textAnchor="middle" fill={tokens.textMuted} fontSize="10" fontFamily={tokens.fontMono}>{c.id}</text>
          </g>
        ))}
      </Box>
      <Box sx={{ display: 'flex', gap: 2.5, flexWrap: 'wrap', px: 2, py: 1.25, borderTop: 1, borderColor: 'divider' }}>
        {[
          { c: tokens.status.idle, t: 'Camera · not connected' },
          { c: tokens.status.healthy, t: 'Camera · streaming' },
          { c: tokens.status.warning, t: 'Elevated density' },
          { c: tokens.status.critical, t: 'Alert' },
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
