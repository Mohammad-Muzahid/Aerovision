import Box from '@mui/material/Box'
import Skeleton from '@mui/material/Skeleton'
import Typography from '@mui/material/Typography'
import { useSystemStatus } from '../hooks/systemStatusContext'
import { tokens } from '../theme/tokens'
import { PhaseBadge } from './PhaseBadge'
import { StatusPill } from './StatusPill'

/** Live status of every platform component, straight from GET /api/v1/system/status. */
export function ComponentList({ showDetail = false }: { showDetail?: boolean }) {
  const { components } = useSystemStatus()
  if (components.loading) return <>{[0, 1, 2, 3, 4, 5].map((i) => <Skeleton key={i} height={34} />)}</>
  if (components.error && !components.data)
    return <Typography color="error.main" variant="caption">Cannot reach the API: {components.error}</Typography>
  return (
    <Box component="ul" sx={{ listStyle: 'none', m: 0, p: 0 }}>
      {(components.data ?? []).map((c) => (
        <Box component="li" key={c.name} sx={{ display: 'flex', alignItems: 'center', gap: 1.5, py: 1.1,
          borderBottom: `1px solid ${tokens.border}`, '&:last-of-type': { borderBottom: 0 } }}>
          <Box sx={{ flex: 1, minWidth: 0 }}>
            <Typography sx={{ fontWeight: 500 }}>{c.name}</Typography>
            {showDetail && <Typography variant="caption" color="text.secondary">{c.detail}</Typography>}
          </Box>
          {c.state === 'not_configured' && c.phase && <PhaseBadge phase={c.phase} />}
          <StatusPill state={c.state} />
        </Box>
      ))}
    </Box>
  )
}
