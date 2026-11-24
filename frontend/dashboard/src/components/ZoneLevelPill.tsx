import Box from '@mui/material/Box'
import type { ZoneLevel } from '../api/types'
import { tokens } from '../theme/tokens'

const LOOK: Record<ZoneLevel | 'offline', { color: string; label: string }> = {
  normal: { color: tokens.status.healthy, label: 'Normal' },
  busy: { color: tokens.status.warning, label: 'Busy' },
  over: { color: tokens.status.critical, label: 'Over capacity' },
  unset: { color: tokens.status.idle, label: 'No limit set' },
  offline: { color: tokens.status.idle, label: 'Camera not live' },
}

export function ZoneLevelPill({ level }: { level: ZoneLevel | 'offline' }) {
  const { color, label } = LOOK[level]
  return (
    <Box component="span" role="status" sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.75, px: 1, py: 0.25,
      borderRadius: 1, fontSize: 11, fontWeight: 600, letterSpacing: '0.04em', textTransform: 'uppercase', color,
      bgcolor: `${color}1A`, border: `1px solid ${color}33`, whiteSpace: 'nowrap' }}>
      <Box component="span" sx={{ width: 6, height: 6, borderRadius: '50%', bgcolor: color }} />
      {label}
    </Box>
  )
}
