import Box from '@mui/material/Box'
import Paper from '@mui/material/Paper'
import Typography from '@mui/material/Typography'
import type { ReactNode } from 'react'

interface PanelProps {
  title: string
  subtitle?: string
  action?: ReactNode
  children: ReactNode
  /** remove the body padding, for maps and tables that run to the edge */
  flush?: boolean
}

export function Panel({ title, subtitle, action, children, flush = false }: PanelProps) {
  return (
    <Paper component="section" aria-label={title} sx={{ display: 'flex', flexDirection: 'column', minWidth: 0, height: '100%' }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, px: 2, py: 1.5, borderBottom: 1, borderColor: 'divider' }}>
        <Box sx={{ minWidth: 0 }}>
          <Typography variant="h2" component="h2">{title}</Typography>
          {subtitle && <Typography variant="caption" color="text.secondary">{subtitle}</Typography>}
        </Box>
        {action && <Box sx={{ ml: 'auto', display: 'flex', alignItems: 'center', gap: 1 }}>{action}</Box>}
      </Box>
      <Box sx={{ p: flush ? 0 : 2, flex: 1, minHeight: 0 }}>{children}</Box>
    </Paper>
  )
}
