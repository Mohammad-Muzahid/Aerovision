import Box from '@mui/material/Box'
import type { CameraState } from '../api/types'
import { tokens } from '../theme/tokens'

const LOOK: Record<CameraState | 'off', { color: string; label: string }> = {
  live: { color: tokens.status.healthy, label: 'Live' },
  starting: { color: tokens.status.info, label: 'Starting' },
  reconnecting: { color: tokens.status.warning, label: 'Reconnecting' },
  stopped: { color: tokens.status.idle, label: 'Stopped' },
  off: { color: tokens.status.idle, label: 'Off' },
}

export function CameraStatePill({ state }: { state: CameraState | 'off' }) {
  const { color, label } = LOOK[state]
  return (
    <Box component="span" role="status"
      sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.75, px: 1, py: 0.25, borderRadius: 1, fontSize: 11,
        fontWeight: 600, letterSpacing: '0.04em', textTransform: 'uppercase', color, bgcolor: 'rgba(10,16,28,0.82)',
        border: `1px solid ${color}55`, whiteSpace: 'nowrap', backdropFilter: 'blur(4px)' }}>
      <Box component="span" sx={{ width: 6, height: 6, borderRadius: '50%', bgcolor: color,
        animation: state === 'live' ? 'avPulse 1.6s ease-in-out infinite' : 'none',
        '@keyframes avPulse': { '50%': { opacity: 0.35 } } }} />
      {label}
    </Box>
  )
}
