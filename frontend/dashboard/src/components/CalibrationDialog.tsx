import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api, cameraSnapshotUrl } from '../api/client'
import type { CalibrationOut, Pt } from '../api/types'
import { TERMINAL_PLAN, type FloorPlan } from '../config/floorPlan'
import { tokens } from '../theme/tokens'

interface Pair { img: Pt; floor?: Pt }

const MARK = ['#38BDF8', '#F59E0B', '#22C55E', '#EC5CB6', '#A78BFA', '#F87171', '#2DD4BF', '#FACC15']

/**
 * Calibrates one camera: click a spot on the floor in the camera image, then the same spot on the map, at
 * least four times (spread out, not in a line). The API fits the image-to-floor mapping and reports its error.
 */
export function CalibrationDialog({ cameraId, cameraName, existing, open, onClose, onSaved, plan = TERMINAL_PLAN }: {
  cameraId: string; cameraName: string; existing: CalibrationOut | null
  open: boolean; onClose: () => void; onSaved: (c: CalibrationOut) => void; plan?: FloorPlan
}) {
  const U = plan.U
  const step = plan.grid * U
  const [pairs, setPairs] = useState<Pair[]>(() =>
    existing ? existing.image_points.map((img, i) => ({ img, floor: existing.floor_points[i] })) : [])
  const [stamp, setStamp] = useState(() => Date.now())
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const complete = pairs.filter((p) => p.floor)
  const waitingForMap = pairs.length > 0 && !pairs[pairs.length - 1].floor

  const onImage = (e: React.MouseEvent<HTMLImageElement>) => {
    const r = e.currentTarget.getBoundingClientRect()
    const pt: Pt = [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height]
    setPairs((ps) => (waitingForMap ? [...ps.slice(0, -1), { img: pt }] : [...ps, { img: pt }]))
  }
  const onMap = (e: React.MouseEvent<SVGSVGElement>) => {
    if (!waitingForMap) return
    const svg = e.currentTarget
    const p = svg.createSVGPoint()
    p.x = e.clientX
    p.y = e.clientY
    const m = svg.getScreenCTM()
    if (!m) return
    const { x, y } = p.matrixTransform(m.inverse())
    setPairs((ps) => [...ps.slice(0, -1), { ...ps[ps.length - 1], floor: [x / U, y / U] }])
  }
  const save = async () => {
    setBusy(true)
    setError(null)
    try {
      const out = await api.saveCalibration(cameraId, complete.map((p) => p.img), complete.map((p) => p.floor!))
      onSaved(out)
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog open={open} onClose={onClose} fullWidth maxWidth="lg">
      <DialogTitle>Calibrate {cameraName}</DialogTitle>
      <DialogContent sx={{ display: 'grid', gap: 2 }}>
        <Typography variant="body2" color="text.secondary">
          {waitingForMap
            ? `Now click the same spot on the map (point ${pairs.length}).`
            : `Click a spot on the floor in the camera image (point ${pairs.length + 1}), then the same spot on the map. `
              + (plan.kind === 'room' ? 'Use 5 or 6 points on the floor (room corners, where furniture legs meet the floor), spread out; the map is your room, top-left corner = 0 m, 0 m.' : 'Use at least 4 points spread over the floor, such as tile corners or the feet of fixed objects.')}
        </Typography>
        <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' }, alignItems: 'start' }}>
          <Box sx={{ position: 'relative', border: `1px solid ${tokens.border}`, borderRadius: 1, overflow: 'hidden', bgcolor: '#000' }}>
            <Box component="img" src={`${cameraSnapshotUrl(cameraId)}?t=${stamp}`} alt={`${cameraName} still image`}
              onClick={onImage} sx={{ display: 'block', width: '100%', cursor: 'crosshair' }} />
            {pairs.map((p, i) => (
              <Box key={i} sx={{ position: 'absolute', left: `${p.img[0] * 100}%`, top: `${p.img[1] * 100}%`,
                transform: 'translate(-50%, -50%)', width: 20, height: 20, borderRadius: '50%', pointerEvents: 'none',
                bgcolor: MARK[i % MARK.length], color: '#000', fontSize: 11, fontWeight: 700, display: 'grid', placeItems: 'center' }}>
                {i + 1}
              </Box>
            ))}
          </Box>
          <Box component="svg" viewBox={`0 0 ${plan.viewW} ${plan.viewH}`} onClick={onMap} aria-label={plan.kind === 'room' ? 'Room map for calibration' : 'Terminal map for calibration'}
            sx={{ width: '100%', height: 'auto', border: `1px solid ${waitingForMap ? tokens.accent : tokens.border}`, borderRadius: 1,
              cursor: waitingForMap ? 'crosshair' : 'not-allowed', bgcolor: tokens.surface }}>
            {Array.from({ length: Math.floor(plan.viewW / step) + 1 }, (_, i) => (
              <line key={`v${i}`} x1={i * step} x2={i * step} y1={0} y2={plan.viewH} stroke="rgba(148,163,184,0.12)" />
            ))}
            {Array.from({ length: Math.floor(plan.viewH / step) + 1 }, (_, i) => (
              <line key={`h${i}`} y1={i * step} y2={i * step} x1={0} x2={plan.viewW} stroke="rgba(148,163,184,0.12)" />
            ))}
            {plan.zones.map((z) => (
              <g key={z.id}>
                <rect x={z.x} y={z.y} width={z.w} height={z.h} rx="6" fill="rgba(56,189,248,0.04)" stroke={tokens.borderStrong} />
                <text x={z.x + 8} y={z.y + 16} fill={tokens.textMuted} fontSize="12">{z.name}</text>
              </g>
            ))}
            <text x={plan.viewW - 8} y={plan.viewH - 8} textAnchor="end" fill={tokens.textFaint} fontSize="11">grid {plan.grid} m</text>
            {pairs.map((p, i) => p.floor && (
              <g key={i} transform={`translate(${p.floor[0] * U} ${p.floor[1] * U})`}>
                <circle r={10} fill={MARK[i % MARK.length]} />
                <text y="4" textAnchor="middle" fontSize="11" fontWeight="700" fill="#000">{i + 1}</text>
              </g>
            ))}
          </Box>
        </Box>
        {complete.length > 0 && (
          <Typography variant="caption" color="text.secondary" sx={{ fontFamily: tokens.fontMono }}>
            {complete.map((p, i) => `${i + 1}: (${p.floor![0].toFixed(1)} m, ${p.floor![1].toFixed(1)} m)`).join('   ')}
          </Typography>
        )}
        {error && <Alert severity="error">{error}</Alert>}
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={() => setStamp(Date.now())}>New still image</Button>
        <Button onClick={() => setPairs((ps) => ps.slice(0, -1))} disabled={!pairs.length}>Undo point</Button>
        <Button onClick={() => setPairs([])} disabled={!pairs.length}>Clear</Button>
        <Box sx={{ flex: 1 }} />
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" onClick={save} disabled={busy || complete.length < 4 || waitingForMap}>
          {busy ? 'Saving…' : `Save (${complete.length} points)`}
        </Button>
      </DialogActions>
    </Dialog>
  )
}
