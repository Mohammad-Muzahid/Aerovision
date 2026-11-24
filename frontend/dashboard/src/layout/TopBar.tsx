import Box from '@mui/material/Box'
import Chip from '@mui/material/Chip'
import Typography from '@mui/material/Typography'
import { useEffect, useState } from 'react'
import { StatusPill } from '../components/StatusPill'
import { useSystemStatus } from '../hooks/systemStatusContext'
import { tokens } from '../theme/tokens'

function useClock(): Date {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const id = window.setInterval(() => setNow(new Date()), 1000)
    return () => window.clearInterval(id)
  }, [])
  return now
}

const time = (d: Date, timeZone?: string) =>
  d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', second: '2-digit', timeZone, hour12: false })

export function TopBar() {
  const now = useClock()
  const { health } = useSystemStatus()
  const apiState = health.error ? 'down' : health.data ? 'healthy' : 'checking'
  return (
    <Box component="header" sx={{ height: 60, display: 'flex', alignItems: 'center', gap: 2, px: 3, borderBottom: 1,
      borderColor: 'divider', bgcolor: 'rgba(10,16,28,0.85)', backdropFilter: 'blur(8px)', position: 'sticky', top: 0, zIndex: 10 }}>
      <Chip size="small" label="DEMO · SIMULATED TERMINAL" variant="outlined"
        sx={{ borderColor: tokens.borderStrong, color: tokens.textMuted, fontSize: 10.5, letterSpacing: '0.06em' }} />
      <Box sx={{ ml: 'auto', display: 'flex', alignItems: 'center', gap: 3 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
          <Typography variant="caption" color="text.secondary">API</Typography>
          <StatusPill state={apiState} />
          {health.ms !== null && !health.error && (
            <Typography variant="caption" sx={{ fontFamily: tokens.fontMono, color: tokens.textFaint }}>{Math.round(health.ms)} ms</Typography>
          )}
        </Box>
        <Box sx={{ textAlign: 'right' }} aria-label="Clock">
          <Typography sx={{ fontFamily: tokens.fontMono, fontSize: 14, fontWeight: 500 }}>{time(now)}</Typography>
          <Typography sx={{ fontFamily: tokens.fontMono, fontSize: 10.5, color: tokens.textFaint }}>{time(now, 'UTC')} UTC</Typography>
        </Box>
      </Box>
    </Box>
  )
}
