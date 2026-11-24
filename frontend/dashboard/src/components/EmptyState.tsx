import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { SvgIconComponent } from '@mui/icons-material'
import { tokens } from '../theme/tokens'

export function EmptyState({ icon: Icon, title, detail }: { icon: SvgIconComponent; title: string; detail: string }) {
  return (
    <Box sx={{ height: '100%', minHeight: 140, display: 'grid', placeItems: 'center', textAlign: 'center', px: 3 }}>
      <Box>
        <Icon sx={{ fontSize: 28, color: tokens.textFaint, mb: 1 }} />
        <Typography variant="h3">{title}</Typography>
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 0.5, maxWidth: 340 }}>{detail}</Typography>
      </Box>
    </Box>
  )
}
