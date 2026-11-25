import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import FormControlLabel from '@mui/material/FormControlLabel'
import Switch from '@mui/material/Switch'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'
import Typography from '@mui/material/Typography'
import { lazy, Suspense, useState } from 'react'
import { Link as RouterLink, useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import type { CalibrationOut } from '../api/types'
import { CalibrationDialog } from '../components/CalibrationDialog'
import { CctvIcon } from '../components/CctvIcon'
import { cameraTone, TONE_LABEL } from '../components/cctv'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { useCameras } from '../hooks/useCameras'
import { usePolling } from '../hooks/usePolling'
import { tokens } from '../theme/tokens'
import type { View } from '../components/SpatialScene'

const SpatialScene = lazy(() => import('../components/SpatialScene').then((m) => ({ default: m.SpatialScene })))
const webgl = () => {
  try {
    return typeof document !== 'undefined' && !!document.createElement('canvas').getContext('webgl2')
  } catch {
    return false
  }
}

export function SpatialPage() {
  const spatial = usePolling((s) => api.spatial(s), 1000)
  const [refresh, setRefresh] = useState(0)
  const calibrations = usePolling((s) => api.calibrations(s), 10000, refresh)
  const { cameras } = useCameras(5000)
  const [view, setView] = useState<View>('perspective')
  const [density, setDensity] = useState(true)
  const [editing, setEditing] = useState<string | null>(null)
  const name = (id: string) => cameras.find((c) => c.id === id)?.name ?? id
  const calFor = (id: string): CalibrationOut | null => calibrations.data?.find((c) => c.camera_id === id) ?? null
  const [canRender] = useState(webgl)
  const navigate = useNavigate()
  const open = (id: string) => navigate(`/vision?camera=${id}`)

  return (
    <>
      <PageHeader title="3D Spatial View"
        purpose="Where people are on the terminal floor, from calibrated cameras. Positions are in metres." />
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 3fr) minmax(300px, 1fr)' } }}>
        <Panel title="Terminal" subtitle={spatial.data
          ? `${spatial.data.people.length} people on the floor · ${spatial.data.cameras.length} calibrated camera(s) · drag to orbit, scroll to zoom`
          : 'Loading…'}
          action={
            <Box sx={{ display: 'flex', gap: 1, alignItems: 'center' }}>
              <FormControlLabel control={<Switch size="small" checked={density} onChange={(e) => setDensity(e.target.checked)} />}
                label={<Typography variant="caption">Density</Typography>} />
              <ToggleButtonGroup size="small" exclusive value={view} onChange={(_, v) => v && setView(v)} aria-label="Camera view">
                <ToggleButton value="perspective">3D</ToggleButton>
                <ToggleButton value="top">Top</ToggleButton>
              </ToggleButtonGroup>
            </Box>
          } flush>
          <Box sx={{ height: { xs: 360, md: 560 } }}>
            {canRender ? (
              <Suspense fallback={<Typography variant="caption" color="text.secondary" sx={{ p: 2, display: 'block' }}>Loading 3D…</Typography>}>
                <SpatialScene data={spatial.data} view={view} showDensity={density} cameraName={name} onCamera={open} toneOf={(id) => cameraTone(cameras.find((c) => c.id === id))} />
              </Suspense>
            ) : (
              <Typography variant="body2" color="text.secondary" sx={{ p: 3 }}>
                This browser cannot draw 3D (WebGL 2 is unavailable). The Command Centre map shows the same positions in 2D.
              </Typography>
            )}
          </Box>
        </Panel>

        <Box sx={{ display: 'grid', gap: 2, alignContent: 'start', minWidth: 0 }}>
          <Panel title="Calibration" subtitle="Maps each camera's floor to the terminal plan">
            {cameras.length === 0 ? (
              <Typography variant="caption" color="text.secondary">Add a camera on the Command Centre first.</Typography>
            ) : (
              <Box sx={{ display: 'grid', gap: 1.25 }}>
                {cameras.map((c) => {
                  const cal = calFor(c.id)
                  const live = c.stats?.state === 'live'
                  return (
                    <Box key={c.id} sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                      <CctvIcon tone={cameraTone(c)} size={20} title={TONE_LABEL[cameraTone(c)]} />
                      <Box sx={{ minWidth: 0, flex: 1 }}>
                        <Typography variant="body2" noWrap sx={{ fontWeight: 600 }}>
                          <RouterLink to={`/vision?camera=${c.id}`} style={{ color: 'inherit' }} title="Open in Computer Vision">{c.name}</RouterLink>
                        </Typography>
                        <Typography variant="caption" color="text.secondary">
                          {cal ? (cal.image_points.length > 4 ? `Calibrated · ${cal.image_points.length} points · error ${cal.error_m.toFixed(2)} m` : 'Calibrated · 4 points: no error check (a 5th point measures it)') : 'Not calibrated'}
                        </Typography>
                      </Box>
                      <Button size="small" variant={cal ? 'text' : 'outlined'} disabled={!live} onClick={() => setEditing(c.id)}
                        title={live ? undefined : 'The camera must be live to take a still image'}>
                        {cal ? 'Redo' : 'Calibrate'}
                      </Button>
                      {cal && (
                        <Button size="small" color="inherit" onClick={async () => { await api.deleteCalibration(c.id); setRefresh((n) => n + 1) }}>
                          Remove
                        </Button>
                      )}
                    </Box>
                  )
                })}
              </Box>
            )}
          </Panel>
          <Panel title="People on the floor">
            {spatial.data?.people.length ? (
              <Box sx={{ display: 'grid', gap: 0.5, maxHeight: 260, overflow: 'auto' }}>
                {spatial.data.people.map((p) => (
                  <Box key={p.id} sx={{ display: 'flex', gap: 1, fontFamily: tokens.fontMono, fontSize: 12 }}>
                    <Box sx={{ width: 64, fontWeight: 600 }}>{p.id.includes(':') ? 'track' : p.id}</Box>
                    <Box sx={{ flex: 1, color: tokens.textMuted }}>{p.x.toFixed(1)} m, {p.y.toFixed(1)} m</Box>
                    <Box sx={{ color: tokens.textFaint }}>{p.cameras.length} cam</Box>
                  </Box>
                ))}
              </Box>
            ) : (
              <Typography variant="caption" color="text.secondary">
                People appear here when a calibrated camera sees them. Positions use the feet, so feet must be in view.
              </Typography>
            )}
          </Panel>
          <Typography variant="caption" color="text.secondary">
            The terminal is a fictional layout, 200 m × 104 m. Accuracy depends on the calibration points: the error
            shown is how far the clicked map points are from where the fitted mapping puts them.
          </Typography>
        </Box>
      </Box>
      {editing && (
        <CalibrationDialog open cameraId={editing} cameraName={name(editing)} existing={calFor(editing)}
          onClose={() => setEditing(null)} onSaved={() => { setEditing(null); setRefresh((n) => n + 1) }} />
      )}
    </>
  )
}
