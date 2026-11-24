import Box from '@mui/material/Box'
import Tooltip from '@mui/material/Tooltip'
import { tokens } from '../theme/tokens'

/** Marks data that a later development phase delivers, so empty values are never mistaken for zero. */
export function PhaseBadge({ phase }: { phase: string }) {
  return (
    <Tooltip title={`Live data arrives in ${phase}`}>
      <Box component="span" sx={{ fontSize: 10.5, fontWeight: 600, color: tokens.textFaint, px: 0.75, py: 0.125,
        border: `1px dashed ${tokens.borderStrong}`, borderRadius: 1, whiteSpace: 'nowrap' }}>
        {phase}
      </Box>
    </Tooltip>
  )
}
