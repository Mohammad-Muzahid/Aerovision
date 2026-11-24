import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { ReactNode } from 'react'

export function PageHeader({ title, purpose, action }: { title: string; purpose: string; action?: ReactNode }) {
  return (
    <Box sx={{ display: 'flex', alignItems: 'flex-end', gap: 2, mb: 2.5, flexWrap: 'wrap' }}>
      <Box sx={{ minWidth: 0, flex: 1 }}>
        <Typography variant="h1" component="h1">{title}</Typography>
        <Typography color="text.secondary" sx={{ mt: 0.5 }}>{purpose}</Typography>
      </Box>
      {action}
    </Box>
  )
}
