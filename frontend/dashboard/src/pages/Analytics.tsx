import Box from '@mui/material/Box'
import FormControlLabel from '@mui/material/FormControlLabel'
import Switch from '@mui/material/Switch'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import StorageOutlined from '@mui/icons-material/StorageOutlined'
import { useMemo, useState } from 'react'
import { api } from '../api/client'
import type { Occupancy, Zone } from '../api/types'
import { EmptyState } from '../components/EmptyState'
import { OccupancyChart } from '../components/OccupancyChart'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { useCameras } from '../hooks/useCameras'
import { usePolling } from '../hooks/usePolling'
import { formatSeconds } from '../hooks/useZones'
import { tokens } from '../theme/tokens'

const HOURS = Array.from({ length: 24 }, (_, h) => h)
const ALERT_LABEL: Record<string, string> = { camera_offline: 'Camera offline', zone_over_capacity: 'Zone over capacity' }

export function Analytics() {
  const [days, setDays] = useState(7)
  const bucket = days <= 1 ? 'minute' : days <= 14 ? 'hour' : 'day'
  const history = usePolling((s) => api.history(days, bucket, s), 30000, days)
  const { cameras } = useCameras(10000)
  const name = (id: string) => cameras.find((c) => c.id === id)?.name ?? id
  const h = history.data
  const [showDeleted, setShowDeleted] = useState(false)
  // history keeps zones you have since deleted; they are hidden unless you ask for them
  const current = useMemo(() => new Set(h?.current_zones ?? []), [h])
  const deleted = useMemo(() => new Set((h?.series ?? []).map((r) => r.zone_id).filter((id) => !current.has(id))), [h, current])
  const keep = (id: string) => showDeleted || current.has(id)
  const label = (id: string, n: string) => (current.has(id) ? n : `${n} (deleted)`)

  // the trend chart reuses the live occupancy chart: one line per zone, mean people per bucket
  const trend: Occupancy | null = (() => {
    const series = (h?.series ?? []).filter((r) => keep(r.zone_id))
    if (!series.length) return null
    const zones = [...new Map(series.map((r) => [r.zone_id, { id: r.zone_id, name: label(r.zone_id, r.zone_name) } as Zone])).values()]
    const byTime = new Map<string, Record<string, number | string | null>>()
    for (const r of series) {
      const row = byTime.get(r.bucket) ?? { at: r.bucket }
      row[r.zone_id] = Math.round(r.mean * 10) / 10
      byTime.set(r.bucket, row)
    }
    const samples = [...byTime.values()].sort((a, b) => String(a.at).localeCompare(String(b.at))) as Occupancy['samples']
    return { sample_seconds: 0, zones, samples }
  })()

  const profile = (() => {
    const zones = new Map<string, { name: string; hours: (number | null)[] }>()
    for (const r of (h?.hour_of_day ?? []).filter((x) => keep(x.zone_id))) {
      const z = zones.get(r.zone_id) ?? { name: label(r.zone_id, r.zone_name), hours: HOURS.map(() => null) }
      z.hours[r.hour] = r.mean
      zones.set(r.zone_id, z)
    }
    const max = Math.max(1, ...[...zones.values()].flatMap((z) => z.hours.filter((v): v is number => v != null)))
    return { zones: [...zones.entries()], max }
  })()

  return (
    <>
      <PageHeader title="Analytics" purpose="How zone occupancy, alerts and camera-to-camera flow change over days. Stored in PostgreSQL."
        action={
          <ToggleButtonGroup size="small" exclusive value={days} onChange={(_, v) => v && setDays(v)} aria-label="Period">
            <ToggleButton value={1}>24 h</ToggleButton>
            <ToggleButton value={7}>7 days</ToggleButton>
            <ToggleButton value={30}>30 days</ToggleButton>
          </ToggleButtonGroup>
        } />
      {h && !h.available ? (
        <Panel title="History not available">
          <EmptyState icon={StorageOutlined} title="No database connected" detail={h.reason ?? ''} />
        </Panel>
      ) : (
        <Box sx={{ display: 'grid', gap: 2 }}>
          <Panel title="People per zone" subtitle={`Mean people per ${bucket} · last ${days === 1 ? '24 hours' : `${days} days`} · ${h?.timezone ?? ''}`}
            action={deleted.size > 0 && (
              <FormControlLabel sx={{ mr: 0 }} label={<Typography variant="caption" color="text.secondary">Show {deleted.size} deleted zone{deleted.size > 1 ? 's' : ''}</Typography>}
                control={<Switch size="small" checked={showDeleted} onChange={(e) => setShowDeleted(e.target.checked)} />} />
            )}>
            {trend ? <OccupancyChart data={trend} emptyText={`Only one ${bucket} has samples in this period so far. The line appears from the second ${bucket}.`} /> : (
              <Typography variant="caption" color="text.secondary">
                {deleted.size && !showDeleted ? 'Only deleted zones have history in this period.' : 'No zone samples stored yet.'} Zones are sampled every 5 s while their camera is live.
              </Typography>
            )}
          </Panel>
          <Panel title="Busiest hours" subtitle="Mean people by hour of day (local time); darker is busier" flush>
            {profile.zones.length ? (
              <Box sx={{ overflowX: 'auto', p: 2 }}>
                <Box component="table" sx={{ borderCollapse: 'separate', borderSpacing: 2, fontSize: 11, fontFamily: tokens.fontMono }}>
                  <thead>
                    <tr><th />{HOURS.map((hr) => <Box component="th" key={hr} sx={{ color: tokens.textFaint, fontWeight: 400, width: 28 }}>{hr}</Box>)}</tr>
                  </thead>
                  <tbody>
                    {profile.zones.map(([id, z]) => (
                      <tr key={id}>
                        <Box component="th" sx={{ textAlign: 'left', pr: 1.5, color: tokens.textMuted, fontWeight: 500, whiteSpace: 'nowrap', fontFamily: tokens.fontSans }}>{z.name}</Box>
                        {z.hours.map((v, hr) => (
                          <Tooltip key={hr} title={v == null ? `${hr}:00 · no data` : `${hr}:00 · mean ${v.toFixed(1)} people`}>
                            <Box component="td" sx={{ width: 28, height: 22, borderRadius: '3px',
                              bgcolor: v == null ? 'transparent' : tokens.accent, opacity: v == null ? 1 : 0.12 + 0.88 * (v / profile.max),
                              border: v == null ? `1px dashed ${tokens.border}` : 'none' }} />
                          </Tooltip>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </Box>
              </Box>
            ) : <Typography variant="caption" color="text.secondary" sx={{ p: 2, display: 'block' }}>Appears once zones have been sampled.</Typography>}
          </Panel>
          <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', lg: '1fr 1fr' } }}>
            <Panel title="Alerts per day" flush>
              {h?.alerts_per_day?.length ? (
                <Table size="small">
                  <TableHead><TableRow><TableCell>Day</TableCell><TableCell>Alert</TableCell><TableCell align="right">Count</TableCell></TableRow></TableHead>
                  <TableBody>
                    {[...h.alerts_per_day].reverse().map((r) => (
                      <TableRow key={`${r.day}-${r.type}`}>
                        <TableCell sx={{ fontFamily: tokens.fontMono }}>{r.day}</TableCell>
                        <TableCell>{ALERT_LABEL[r.type] ?? r.type}</TableCell>
                        <TableCell align="right" sx={{ fontFamily: tokens.fontMono }}>{r.count}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              ) : <Typography variant="caption" color="text.secondary" sx={{ p: 2, display: 'block' }}>No alerts in this period.</Typography>}
            </Panel>
            <Panel title="Camera to camera" subtitle="Re-ID handovers in this period" flush>
              {h?.handovers?.length ? (
                <Table size="small">
                  <TableHead><TableRow><TableCell>From → to</TableCell><TableCell align="right">People</TableCell><TableCell align="right">Mean time</TableCell></TableRow></TableHead>
                  <TableBody>
                    {h.handovers.map((r) => (
                      <TableRow key={`${r.from_camera}-${r.to_camera}`}>
                        <TableCell>{name(r.from_camera)} → {name(r.to_camera)}</TableCell>
                        <TableCell align="right" sx={{ fontFamily: tokens.fontMono }}>{r.count}</TableCell>
                        <TableCell align="right" sx={{ fontFamily: tokens.fontMono }}>{formatSeconds(r.mean_transit_seconds)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              ) : <Typography variant="caption" color="text.secondary" sx={{ p: 2, display: 'block' }}>No handovers recorded yet.</Typography>}
            </Panel>
          </Box>
          {h?.stored && (
            <Typography variant="caption" color="text.secondary">
              Stored so far: {h.stored.zone_occupancy?.toLocaleString()} zone samples, {h.stored.alerts} alerts,
              {' '}{h.stored.camera_states} camera state changes, {h.stored.reid_handovers} handovers. Only counts are stored: no images, no positions, no identities.
            </Typography>
          )}
        </Box>
      )}
    </>
  )
}
