import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import MenuItem from '@mui/material/MenuItem'
import Paper from '@mui/material/Paper'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import TrackChangesOutlined from '@mui/icons-material/TrackChangesOutlined'
import VideocamOutlined from '@mui/icons-material/VideocamOutlined'
import { Link as RouterLink, useSearchParams } from 'react-router-dom'
import type { CameraStats } from '../api/types'
import { CameraView } from '../components/CameraView'
import { EmptyState } from '../components/EmptyState'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { StageTimings } from '../components/StageTimings'
import { useCameras } from '../hooks/useCameras'
import { tokens } from '../theme/tokens'

const CLASS_COLOUR: Record<string, string> = { person: '#38BDF8', backpack: '#22C55E', handbag: '#EC5CB6', suitcase: '#FBBF24' }
const n = (v: number | null | undefined, d = 1) => (v === null || v === undefined ? '—' : v.toFixed(d))

function Facts({ stats }: { stats: CameraStats | null }) {
  const rows: [string, string][] = [
    ['Device', stats?.device?.toUpperCase() ?? '—'],
    ['Resolution', stats?.resolution ? `${stats.resolution[0]} × ${stats.resolution[1]}` : '—'],
    ['Camera FPS', n(stats?.capture_fps)],
    ['Processed FPS', n(stats?.processed_fps)],
    ['Frames processed', stats ? stats.frames_processed.toLocaleString() : '—'],
    ['Frames skipped', stats ? stats.dropped_frames.toLocaleString() : '—'],
    ['Track IDs so far', stats ? String(stats.unique_track_ids) : '—'],
    ['Running for', stats?.uptime_seconds != null ? `${Math.floor(stats.uptime_seconds / 60)}m ${Math.round(stats.uptime_seconds % 60)}s` : '—'],
  ]
  return (
    <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 1.5 }}>
      {rows.map(([k, v]) => (
        <Box key={k}>
          <Typography variant="overline" color="text.secondary" sx={{ display: 'block', lineHeight: 1.6 }}>{k}</Typography>
          <Typography sx={{ fontFamily: tokens.fontMono, fontSize: 14, fontWeight: 600 }}>{v}</Typography>
        </Box>
      ))}
    </Box>
  )
}

export function ComputerVision() {
  const { cameras, loading } = useCameras()
  const [params, setParams] = useSearchParams()
  const camera = cameras.find((c) => c.id === params.get('camera')) ?? cameras[0]
  const stats = camera?.stats ?? null
  const live = stats?.state === 'live'

  if (!loading && !camera) {
    return (
      <>
        <PageHeader title="Computer Vision" purpose="What the detection and tracking pipeline finds, frame by frame." />
        <Paper sx={{ py: 6 }}>
          <EmptyState icon={VideocamOutlined} title="No cameras yet" detail="Add a camera on the Live Cameras page to see detections here." />
          <Box sx={{ textAlign: 'center', mt: 1 }}><Button component={RouterLink} to="/cameras" variant="outlined">Go to Live Cameras</Button></Box>
        </Paper>
      </>
    )
  }

  return (
    <>
      <PageHeader title="Computer Vision" purpose="What the detection and tracking pipeline finds, frame by frame."
        action={camera && (
          <TextField select size="small" label="Camera" value={camera.id} sx={{ minWidth: 220 }}
            onChange={(e) => setParams({ camera: e.target.value })}>
            {cameras.map((c) => <MenuItem key={c.id} value={c.id}>{c.name}</MenuItem>)}
          </TextField>
        )} />
      {camera && (
        <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 2fr) minmax(320px, 1fr)' } }}>
          <Panel title={camera.name} subtitle="YOLO26n detection · ByteTrack tracking · boxes, anonymous track IDs and trails" flush>
            <CameraView camera={camera} rounded={false} />
            <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', p: 2 }}>
              {Object.keys(CLASS_COLOUR).map((label) => (
                <Box key={label} sx={{ display: 'inline-flex', alignItems: 'center', gap: 1, px: 1.25, py: 0.5, borderRadius: 1,
                  border: `1px solid ${tokens.border}` }}>
                  <Box sx={{ width: 8, height: 8, borderRadius: '2px', bgcolor: CLASS_COLOUR[label] }} />
                  <Typography variant="caption" sx={{ textTransform: 'capitalize' }}>{label}</Typography>
                  <Typography variant="caption" sx={{ fontFamily: tokens.fontMono, fontWeight: 600 }}>
                    {live ? (stats?.counts[label] ?? 0) : '—'}
                  </Typography>
                </Box>
              ))}
            </Box>
          </Panel>
          <Box sx={{ display: 'grid', gap: 2, alignContent: 'start', minWidth: 0 }}>
            <Panel title="Pipeline timing" subtitle="Measured on this machine · mean of the last 60 frames">
              <StageTimings stats={live ? stats : null} />
            </Panel>
            <Panel title="Stream"><Facts stats={stats} /></Panel>
          </Box>
          <Box sx={{ gridColumn: '1 / -1' }}>
            <Panel title="Objects tracked now" subtitle="Anonymous IDs that exist only while the object is in view" flush>
              {live && stats.active_tracks.length > 0 ? (
                <Table size="small">
                  <TableHead>
                    <TableRow><TableCell>Track</TableCell><TableCell>Class</TableCell><TableCell align="right">Confidence</TableCell><TableCell align="right">In view for</TableCell></TableRow>
                  </TableHead>
                  <TableBody>
                    {stats.active_tracks.map((t) => (
                      <TableRow key={t.track_id}>
                        <TableCell sx={{ fontFamily: tokens.fontMono }}>#{t.track_id}</TableCell>
                        <TableCell>
                          <Box sx={{ display: 'inline-flex', alignItems: 'center', gap: 1, textTransform: 'capitalize' }}>
                            <Box sx={{ width: 8, height: 8, borderRadius: '2px', bgcolor: CLASS_COLOUR[t.label] ?? tokens.textMuted }} />
                            {t.label}
                          </Box>
                        </TableCell>
                        <TableCell align="right" sx={{ fontFamily: tokens.fontMono }}>{t.confidence.toFixed(2)}</TableCell>
                        <TableCell align="right" sx={{ fontFamily: tokens.fontMono }}>{t.age_seconds.toFixed(1)} s</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              ) : (
                <EmptyState icon={TrackChangesOutlined} title={live ? 'Nothing tracked right now' : 'Camera not live'}
                  detail={live ? 'People and luggage appear here as soon as the camera sees them.' : 'Tracks appear once the camera is streaming.'} />
              )}
            </Panel>
          </Box>
        </Box>
      )}
    </>
  )
}
