import Box from '@mui/material/Box'
import Paper from '@mui/material/Paper'
import Typography from '@mui/material/Typography'
import type { SvgIconComponent } from '@mui/icons-material'
import { tokens } from '../theme/tokens'
import { PhaseBadge } from './PhaseBadge'

interface KpiCardProps {
  label: string
  icon: SvgIconComponent
  /** the measured value; null shows a dash with the phase that will provide it */
  value: string | null
  unit?: string
  hint: string
  phase?: string
}

export function KpiCard({ label, icon: Icon, value, unit, hint, phase }: KpiCardProps) {
  const live = value !== null
  return (
    <Paper sx={{ p: 2, display: 'flex', flexDirection: 'column', gap: 1, minWidth: 0 }} aria-label={label}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
        <Icon sx={{ fontSize: 16, color: live ? tokens.accent : tokens.textFaint }} />
        <Typography variant="overline" color="text.secondary" noWrap sx={{ flex: 1 }}>{label}</Typography>
      </Box>
      <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 0.5 }}>
        <Typography sx={{ fontSize: 26, fontWeight: 600, lineHeight: 1.1, color: live ? 'text.primary' : tokens.textFaint }}>
          {live ? value : '—'}
        </Typography>
        {live && unit && <Typography variant="caption" color="text.secondary">{unit}</Typography>}
      </Box>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
        <Typography variant="caption" color="text.secondary" noWrap title={hint} sx={{ flex: 1, minWidth: 0 }}>{hint}</Typography>
        {!live && phase && <PhaseBadge phase={phase} />}
      </Box>
    </Paper>
  )
}
