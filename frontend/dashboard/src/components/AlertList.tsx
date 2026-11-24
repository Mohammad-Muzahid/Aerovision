import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import ErrorOutlineOutlined from '@mui/icons-material/ErrorOutlineOutlined'
import NotificationsNoneOutlined from '@mui/icons-material/NotificationsNoneOutlined'
import WarningAmberOutlined from '@mui/icons-material/WarningAmberOutlined'
import type { Alert } from '../api/types'
import { tokens } from '../theme/tokens'
import { EmptyState } from './EmptyState'

const since = (iso: string) => {
  const s = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 1000))
  return s < 60 ? `${s} s ago` : s < 3600 ? `${Math.floor(s / 60)} min ago` : `${Math.floor(s / 3600)} h ago`
}

/** Active alerts first (icon + word + colour, never colour alone), then recently cleared ones, muted. */
export function AlertList({ active, recent, limit = 6 }: { active: Alert[]; recent: Alert[]; limit?: number }) {
  if (active.length === 0 && recent.length === 0) {
    return <EmptyState icon={NotificationsNoneOutlined} title="No alerts"
      detail="Cameras going offline and zones going over capacity appear here." />
  }
  const rows = [...active.map((a) => ({ a, live: true })), ...recent.map((a) => ({ a, live: false }))].slice(0, limit)
  return (
    <Box sx={{ display: 'grid', gap: 1 }}>
      {rows.map(({ a, live }) => {
        const critical = a.severity === 'critical'
        const color = !live ? tokens.textFaint : critical ? tokens.status.critical : tokens.status.warning
        const Icon = critical ? ErrorOutlineOutlined : WarningAmberOutlined
        return (
          <Box key={`${a.id}-${a.raised_at}`} sx={{ display: 'flex', gap: 1.25, p: 1.25, borderRadius: 1,
            border: `1px solid ${live ? `${color}55` : tokens.border}`, bgcolor: live ? `${color}12` : 'transparent' }}>
            <Icon sx={{ fontSize: 18, color, mt: '1px' }} />
            <Box sx={{ minWidth: 0, flex: 1 }}>
              <Typography variant="body2" sx={{ fontWeight: 600, color: live ? 'text.primary' : 'text.secondary' }}>{a.title}</Typography>
              <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>{a.detail}</Typography>
              <Typography variant="caption" sx={{ color: tokens.textFaint }}>
                {live ? `${critical ? 'Critical' : 'Warning'} · since ${since(a.raised_at)}` : `Cleared ${since(a.cleared_at!)}`}
              </Typography>
            </Box>
          </Box>
        )
      })}
    </Box>
  )
}
