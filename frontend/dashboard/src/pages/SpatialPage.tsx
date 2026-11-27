import Box from '@mui/material/Box'
import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import FormControlLabel from '@mui/material/FormControlLabel'
import Switch from '@mui/material/Switch'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'
import Typography from '@mui/material/Typography'
import { lazy, Suspense, useState } from 'react'
import { Link as RouterLink, useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import type { CalibrationOut, RoomScan } from '../api/types'
import { useFloorPlan } from '../hooks/useFloorPlan'
import { CalibrationDialog } from '../components/CalibrationDialog'
import { FloorEditor } from '../components/FloorEditor'
import { CctvIcon } from '../components/CctvIcon'
import { cameraTone, TONE_LABEL } from '../components/cctv'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { useCameras } from '../hooks/useCameras'
import { usePolling } from '../hooks/usePolling'
import { tokens } from '../theme/tokens'
import type { View } from '../components/SpatialScene'

const ScanView = lazy(() => import('../components/ScanView').then((m) => ({ default: m.ScanView })))
const SpatialScene = lazy(() => import('../components/SpatialScene').then((m) => ({ default: m.SpatialScene })))
const webgl = () => {
  try {
    return typeof document !== 'undefined' && !!document.createElement('canvas').getContext('webgl2')
  } catch {
    return false
  }
}

type Mode = 'plan' | 'scan'

/** Option B: a 3D scan of what one camera sees, estimated from its latest frame. */
function ScanPanel({ canRender }: { canRender: boolean }) {
  const { cameras } = useCameras(5000)
  const live = cameras.filter((c) => c.stats?.state === 'live')
  const [cameraId, setCameraId] = useState('')
  const [fov, setFov] = useState(70)
  const [scan, setScan] = useState<RoomScan | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const chosen = live.find((c) => c.id === cameraId) ?? live[0]
  const run = async () => {
    if (!chosen) return
    setBusy(true)
    setError(null)
    try { setScan(await api.scanRoom(chosen.id, fov)) } catch (e) { setError(e instanceof Error ? e.message : String(e)) } finally { setBusy(false) }
  }
  return (
    <Panel title="3D scan" flush
      subtitle={scan ? `${(scan.points.length / 3).toLocaleString()} points · ${scan.depth_min}–${scan.depth_max} m from the camera · ${scan.seconds} s · drag to orbit, scroll to zoom`
        : 'Estimates the depth of every pixel in one camera still and builds a 3D point cloud of the room'}
      action={
        <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
          <TextField select size="small" label="Camera" value={chosen?.id ?? ''} onChange={(e) => setCameraId(e.target.value)} sx={{ minWidth: 160 }} disabled={!live.length}>
            {live.map((c) => <MenuItem key={c.id} value={c.id}>{c.name}</MenuItem>)}
          </TextField>
          <TextField size="small" type="number" label="Field of view (°)" value={fov} onChange={(e) => setFov(Number(e.target.value))} sx={{ width: 130 }}
            slotProps={{ htmlInput: { min: 30, max: 150 } }} helperText={undefined} />
          <Button variant="contained" onClick={run} disabled={busy || !chosen || fov < 30 || fov > 150}>{busy ? 'Scanning…' : scan ? 'Scan again' : 'Scan'}</Button>
        </Box>
      }>
      <Box sx={{ height: { xs: 360, md: 560 }, position: 'relative' }}>
        {!live.length ? (
          <Typography variant="body2" color="text.secondary" sx={{ p: 3 }}>Switch a camera on first: the scan uses its latest frame.</Typography>
        ) : error ? (
          <Alert severity="error" sx={{ m: 2 }}>{error}</Alert>
        ) : scan && canRender ? (
          <Suspense fallback={<Typography variant="caption" color="text.secondary" sx={{ p: 2, display: 'block' }}>Loading 3D…</Typography>}>
            <ScanView scan={scan} />
          </Suspense>
        ) : (
          <Typography variant="body2" color="text.secondary" sx={{ p: 3 }}>
            Point the camera at the room, then press Scan. The first scan loads the depth model (a few seconds); later scans are quick.
          </Typography>
        )}
      </Box>
      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', px: 2, py: 1.25, borderTop: 1, borderColor: 'divider' }}>
        An estimate from one picture by {scan?.model ?? 'Depth Anything V2 Metric Indoor Small'}, running on this Mac, not a laser scan:
        distances are approximate and glass, mirrors and screens come out wrong. Set the field of view to your camera's (often 60–80° for
        laptop and phone cameras; check its specifications). Nothing is stored; faces are pixelated in the scan when that setting is on.
      </Typography>
    </Panel>
  )
}

const METHOD: Record<string, string> = {
  single: 'Placed by one camera from the feet',
  fused: 'Feet from several cameras, weighted by calibration error',
  triangulated: 'Head triangulated across cameras (feet hidden or cameras disagreed)',
}

export function SpatialPage() {
  const spatial = usePolling((s) => api.spatial(s), 1000)
  const [refresh, setRefresh] = useState(0)
  const [planNonce, setPlanNonce] = useState(0)
  const plan = useFloorPlan(planNonce)
  const [mode, setMode] = useState<Mode>('plan')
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
        purpose="Where people are on the floor, from calibrated cameras, or a 3D scan of what a camera sees. Positions are in metres."
        action={
          <ToggleButtonGroup size="small" exclusive value={mode} onChange={(_, v: Mode | null) => v && setMode(v)} aria-label="What to show">
            <ToggleButton value="plan">A · Floor plan</ToggleButton>
            <ToggleButton value="scan">B · 3D scan</ToggleButton>
          </ToggleButtonGroup>
        } />
      {mode === 'scan' ? <ScanPanel canRender={canRender} /> : (
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 3fr) minmax(300px, 1fr)' } }}>
        <Box sx={{ display: 'grid', gap: 2, alignContent: 'start', minWidth: 0 }}>
        <Panel title="Floor plan" flush
          subtitle={`${plan.rooms.length} room(s) · ${plan.width} m × ${plan.height} m overall · ${plan.walls.length} wall(s) drawn · ${plan.cameras.length} camera(s) placed`}>
          {plan.loaded ? (
            <FloorEditor key={JSON.stringify({ r: plan.rooms, w: plan.walls, d: plan.doors, c: plan.cameras })} saved={{ rooms: plan.rooms, walls: plan.walls, doors: plan.doors, cameras: plan.cameras }}
              cameras={cameras} onSaved={() => { setPlanNonce((n) => n + 1); setRefresh((n) => n + 1) }} />
          ) : (
            <Typography variant="caption" color="text.secondary" sx={{ p: 2, display: 'block' }}>Loading the floor plan…</Typography>
          )}
        </Panel>
        <Panel title="3D view" subtitle={spatial.data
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
            {canRender && plan.loaded ? (
              <Suspense fallback={<Typography variant="caption" color="text.secondary" sx={{ p: 2, display: 'block' }}>Loading 3D…</Typography>}>
                <SpatialScene plan={plan} data={spatial.data} view={view} showDensity={density} cameraName={name} onCamera={open} toneOf={(id) => cameraTone(cameras.find((c) => c.id === id))} />
              </Suspense>
            ) : (
              <Typography variant="body2" color="text.secondary" sx={{ p: 3 }}>
                {canRender ? 'Loading the floor plan…' : 'This browser cannot draw 3D (WebGL 2 is unavailable). The Command Centre map shows the same positions in 2D.'}
              </Typography>
            )}
          </Box>
        </Panel>
        </Box>

        <Box sx={{ display: 'grid', gap: 2, alignContent: 'start', minWidth: 0 }}>
          <Panel title="Calibration" subtitle="Maps each camera's view of the floor to your floor plan">
            {cameras.length === 0 ? (
              <Typography variant="caption" color="text.secondary">Add a camera on the Command Centre first.</Typography>
            ) : (
              <Box sx={{ display: 'grid', gap: 1.25 }}>
                {cameras.map((c) => {
                  const cal = calFor(c.id)
                  const pose = spatial.data?.cameras.find((x) => x.camera_id === c.id)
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
                        {pose?.position && (
                          <Typography variant="caption" color="text.secondary" component="div"
                            title="Worked out from the calibration points. If this is far from where the camera really hangs, redo the calibration.">
                            Estimated mount height {pose.position[2].toFixed(1)} m · view {pose.hfov_deg?.toFixed(0)}°{pose.focal_estimated ? '' : ' (assumed)'}
                          </Typography>
                        )}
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
                    <Box sx={{ color: tokens.textMuted }} title="Height triangulated from two or more cameras">
                      {p.height_m != null ? `${p.height_m.toFixed(2)} m tall` : ''}
                    </Box>
                    <Box sx={{ color: tokens.textFaint }} title={METHOD[p.method]}>{p.cameras.length} cam</Box>
                  </Box>
                ))}
              </Box>
            ) : (
              <Typography variant="caption" color="text.secondary">
                People appear here when a calibrated camera sees them. Positions use the feet; with two or more calibrated
                cameras the head is triangulated too, which gives a height and a position when the feet are hidden.
              </Typography>
            )}
          </Panel>
          <Typography variant="caption" color="text.secondary">
            Calibrate after drawing the floor plan, with 5–6 points on the floor. Placing a camera on the plan sets where its icon
            stands; calibration is what maps people to the floor. Accuracy depends on the calibration points: the error
            shown is how far the clicked map points are from where the fitted mapping puts them.
          </Typography>
        </Box>
      </Box>
      )}
      {editing && (
        <CalibrationDialog plan={plan} open cameraId={editing} cameraName={name(editing)} existing={calFor(editing)}
          onClose={() => setEditing(null)} onSaved={() => { setEditing(null); setRefresh((n) => n + 1) }} />
      )}
    </>
  )
}
