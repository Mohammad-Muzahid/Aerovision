import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Paper from '@mui/material/Paper'
import Typography from '@mui/material/Typography'
import PentagonOutlined from '@mui/icons-material/PentagonOutlined'
import { Link as RouterLink } from 'react-router-dom'
import { api } from '../api/client'
import type { Zone } from '../api/types'
import { AlertList } from '../components/AlertList'
import { EmptyState } from '../components/EmptyState'
import { OccupancyChart } from '../components/OccupancyChart'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { ZoneLevelPill } from '../components/ZoneLevelPill'
import { useCameras } from '../hooks/useCameras'
import { usePolling } from '../hooks/usePolling'
import { formatSeconds, useAlerts, useZones, ZONE_KIND_LABEL } from '../hooks/useZones'
import { tokens } from '../theme/tokens'

function ZoneCard({ zone, camera }: { zone: Zone; camera: string }) {
  const s = zone.stats
  const pct = s && zone.capacity ? Math.min(100, (100 * s.occupancy) / zone.capacity) : null
  const barColor = s?.level === 'over' ? tokens.status.critical : s?.level === 'busy' ? tokens.status.warning : tokens.accent
  return (
    <Paper component="section" aria-label={zone.name} sx={{ p: 2, display: 'grid', gap: 1.5, minWidth: 0 }}>
      <Box sx={{ display: 'flex', alignItems: 'flex-start', gap: 1 }}>
        <Box sx={{ minWidth: 0, flex: 1 }}>
          <Typography variant="h3" noWrap>{zone.name}</Typography>
          <Typography variant="caption" color="text.secondary" noWrap sx={{ display: 'block' }}>
            {ZONE_KIND_LABEL[zone.kind]} · {camera}
          </Typography>
        </Box>
        <ZoneLevelPill level={s ? s.level : 'offline'} />
      </Box>
      <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 0.75 }}>
        <Typography sx={{ fontSize: 30, fontWeight: 600, lineHeight: 1, color: s ? 'text.primary' : tokens.textFaint }}>
          {s ? s.occupancy : '—'}
        </Typography>
        <Typography variant="caption" color="text.secondary">
          {zone.capacity ? `of ${zone.capacity} people` : 'people inside'}
        </Typography>
      </Box>
      {zone.capacity && (
        <Box sx={{ height: 6, borderRadius: 1, bgcolor: tokens.border, overflow: 'hidden' }} role="meter"
          aria-valuemin={0} aria-valuemax={zone.capacity} aria-valuenow={s?.occupancy ?? 0} aria-label={`${zone.name} occupancy`}>
          <Box sx={{ height: '100%', width: `${pct ?? 0}%`, bgcolor: barColor, transition: 'width .4s' }} />
        </Box>
      )}
      <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 1 }}>
        {[
          ['Average stay', s ? formatSeconds(s.mean_dwell_seconds) : '—'],
          ['Longest now', s ? formatSeconds(s.longest_dwell_seconds) : '—'],
          ['In / out', s ? `${s.entries} / ${s.exits}` : '—'],
        ].map(([k, v]) => (
          <Box key={k} sx={{ minWidth: 0 }}>
            <Typography variant="overline" color="text.secondary" noWrap sx={{ display: 'block', lineHeight: 1.6 }}>{k}</Typography>
            <Typography sx={{ fontFamily: tokens.fontMono, fontSize: 13, fontWeight: 600 }} noWrap>{v}</Typography>
          </Box>
        ))}
      </Box>
    </Paper>
  )
}

export function PassengerFlow() {
  const { zones, loading } = useZones(2000)
  const { cameras } = useCameras(5000)
  const { active, recent } = useAlerts()
  const occupancy = usePolling((s) => api.occupancy(s), 5000)
  const cameraName = (id: string) => cameras.find((c) => c.id === id)?.name ?? id

  return (
    <>
      <PageHeader title="Flight & Passenger Flow"
        purpose="How many people are in each zone, how long they stay, and which zones are over capacity." />
      {!loading && zones.length === 0 ? (
        <Paper sx={{ py: 6 }}>
          <EmptyState icon={PentagonOutlined} title="No zones yet"
            detail="Draw zones such as a queue or a gate on a live camera in Computer Vision. Their counts appear here." />
          <Box sx={{ textAlign: 'center', mt: 1 }}>
            <Button component={RouterLink} to="/vision" variant="outlined">Go to Computer Vision</Button>
          </Box>
        </Paper>
      ) : (
        <Box sx={{ display: 'grid', gap: 2 }}>
          <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: 'repeat(2, minmax(0, 1fr))', xl: 'repeat(3, minmax(0, 1fr))' } }}>
            {zones.map((z) => <ZoneCard key={z.id} zone={z} camera={cameraName(z.camera_id)} />)}
          </Box>
          <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 2fr) minmax(320px, 1fr)' } }}>
            <Panel title="People in each zone" subtitle="Last hour, sampled every 5 s · gaps mean the camera was not live">
              {occupancy.data ? <OccupancyChart data={occupancy.data} />
                : <Typography variant="caption" color="text.secondary">Loading…</Typography>}
            </Panel>
            <Panel title="Alerts"><AlertList active={active} recent={recent} /></Panel>
          </Box>
        </Box>
      )}
      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 2 }}>
        Counts come from anonymous per-camera track IDs. A person seen by two cameras is counted by each until Re-ID
        links them (Phase 3). History is kept in memory for one hour and resets when the API restarts.
      </Typography>
    </>
  )
}
