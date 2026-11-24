import Box from '@mui/material/Box'
import type { ComponentState } from '../api/types'
import { tokens } from '../theme/tokens'

const LOOK: Record<ComponentState | 'checking', { color: string; label: string }> = {
  healthy: { color: tokens.status.healthy, label: 'Healthy' },
  degraded: { color: tokens.status.warning, label: 'Degraded' },
  down: { color: tokens.status.critical, label: 'Down' },
  not_configured: { color: tokens.status.idle, label: 'Not connected' },
  checking: { color: tokens.status.idle, label: 'Checking' },
}

/** A small dot and word for a component's state. Colour is never the only signal: the word is always shown. */
export function StatusPill({ state }: { state: ComponentState | 'checking' }) {
  const { color, label } = LOOK[state]
  return (
    <Box
      component="span"
      role="status"
      sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.75, px: 1, py: 0.25, borderRadius: 1,
        fontSize: 11, fontWeight: 600, letterSpacing: '0.04em', textTransform: 'uppercase', color,
        bgcolor: `${color}1A`, border: `1px solid ${color}33`, whiteSpace: 'nowrap' }}
    >
      <Box component="span" sx={{ width: 6, height: 6, borderRadius: '50%', bgcolor: color }} />
      {label}
    </Box>
  )
}
