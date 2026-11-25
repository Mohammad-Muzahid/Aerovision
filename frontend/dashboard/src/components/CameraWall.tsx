import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import IconButton from '@mui/material/IconButton'
import Paper from '@mui/material/Paper'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import AddOutlined from '@mui/icons-material/AddOutlined'
import DeleteOutlineOutlined from '@mui/icons-material/DeleteOutlineOutlined'
import OpenInFullOutlined from '@mui/icons-material/OpenInFullOutlined'
import PauseCircleOutlineOutlined from '@mui/icons-material/PauseCircleOutlineOutlined'
import PlayCircleOutlineOutlined from '@mui/icons-material/PlayCircleOutlineOutlined'
import VideocamOutlined from '@mui/icons-material/VideocamOutlined'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import type { Camera } from '../api/types'
import { AddCameraDialog } from './AddCameraDialog'
import { CameraView } from './CameraView'
import { EmptyState } from './EmptyState'
import { liveTotals } from '../hooks/useCameras'
import { tokens } from '../theme/tokens'

const KIND_LABEL = { webcam: 'Computer camera', stream: 'Network stream', file: 'Video file' } as const
const num = (v: number | null | undefined, digits = 1) => (v === null || v === undefined ? '—' : v.toFixed(digits))

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <Box sx={{ minWidth: 0 }}>
      <Typography variant="overline" color="text.secondary" sx={{ display: 'block', lineHeight: 1.6 }}>{label}</Typography>
      <Typography sx={{ fontFamily: tokens.fontMono, fontSize: 14, fontWeight: 600 }} noWrap>{value}</Typography>
    </Box>
  )
}

/** A camera's name, source, controls (open, switch on or off, remove) and live figures. */
export function CameraDetails({ camera, onChanged, onRemoved, showOpen = true }: {
  camera: Camera; onChanged: () => void; onRemoved?: () => void; showOpen?: boolean
}) {
  const navigate = useNavigate()
  const s = camera.stats
  const [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState<string | null>(null)
  const act = (fn: () => Promise<unknown>, after?: () => void) => () => {
    setBusy(true)
    setFailed(null)
    void fn()
      .then(() => after?.())
      .catch((e: unknown) => setFailed(e instanceof Error ? e.message : 'The request failed'))
      .finally(() => {
        setBusy(false)
        onChanged()
      })
  }
  const remove = () => {
    if (window.confirm(`Remove “${camera.name}”? Its stream stops; nothing recorded is kept.`)) act(() => api.removeCamera(camera.id), onRemoved)()
  }
  const people = s?.counts.person ?? 0
  const luggage = (s?.counts.suitcase ?? 0) + (s?.counts.backpack ?? 0) + (s?.counts.handbag ?? 0)
  const live = s?.state === 'live'
  return (
    <>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, px: 2, pt: 1.5 }}>
        <Box sx={{ minWidth: 0, flex: 1 }}>
          <Typography variant="h3" noWrap>{camera.name}</Typography>
          <Typography variant="caption" color="text.secondary" noWrap sx={{ display: 'block' }} title={camera.target}>
            {KIND_LABEL[camera.kind]} · {camera.target}
          </Typography>
        </Box>
        {showOpen && (
          <Tooltip title="Open in Computer Vision">
            <IconButton size="small" onClick={() => navigate(`/vision?camera=${camera.id}`)} aria-label="Open in Computer Vision">
              <OpenInFullOutlined fontSize="small" />
            </IconButton>
          </Tooltip>
        )}
        <Tooltip title={camera.enabled ? 'Switch off' : 'Switch on'}>
          <span>
            <IconButton size="small" aria-label={camera.enabled ? 'Switch off' : 'Switch on'} disabled={busy}
              onClick={act(() => (camera.enabled ? api.stopCamera(camera.id) : api.startCamera(camera.id)))}>
              {busy ? <CircularProgress size={18} />
                : camera.enabled ? <PauseCircleOutlineOutlined fontSize="small" /> : <PlayCircleOutlineOutlined fontSize="small" />}
            </IconButton>
          </span>
        </Tooltip>
        <Tooltip title="Remove">
          <span>
            <IconButton size="small" onClick={remove} aria-label="Remove camera" disabled={busy}><DeleteOutlineOutlined fontSize="small" /></IconButton>
          </span>
        </Tooltip>
      </Box>
      {failed && <Typography variant="caption" color="error" sx={{ px: 2 }}>{failed}</Typography>}
      <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gap: 1.5, px: 2, py: 1.5 }}>
        <Metric label="People" value={live ? String(people) : '—'} />
        <Metric label="Luggage" value={live ? String(luggage) : '—'} />
        <Metric label="FPS" value={live ? num(s?.processed_fps) : '—'} />
        <Metric label="Delay" value={live && s?.stage_ms.end_to_end != null ? `${num(s.stage_ms.end_to_end, 0)} ms` : '—'} />
      </Box>
    </>
  )
}

function CameraTile({ camera, onChanged }: { camera: Camera; onChanged: () => void }) {
  const navigate = useNavigate()
  return (
    <Paper component="section" sx={{ overflow: 'hidden', display: 'flex', flexDirection: 'column', minWidth: 0 }} aria-label={camera.name}>
      <Box component="button" type="button" onClick={() => navigate(`/vision?camera=${camera.id}`)} aria-label={`Open ${camera.name} in Computer Vision`}
        sx={{ all: 'unset', cursor: 'pointer', display: 'block', '&:focus-visible': { outline: `2px solid ${tokens.accent}` } }}>
        <CameraView camera={camera} rounded={false} />
      </Box>
      <CameraDetails camera={camera} onChanged={onChanged} />
    </Paper>
  )
}

export function CameraWall({ cameras, refresh, loading, error, columns }: {
  cameras: Camera[]; refresh: () => void; loading: boolean; error: string | null
  columns: Record<string, string>
}) {
  const [adding, setAdding] = useState(false)
  const totals = liveTotals(cameras)
  return (
    <>
      {error && !cameras.length && (
        <Typography color="error" variant="body2" sx={{ mb: 2 }}>The API is not answering: {error}</Typography>
      )}
      {cameras.length === 0 ? (loading ? null : (
        <Paper sx={{ py: 6 }}>
          <EmptyState icon={VideocamOutlined} title="No cameras yet"
            detail="Add this computer's camera, or an Android phone streaming over the same Wi-Fi (IP Webcam or DroidCam)." />
          <Box sx={{ textAlign: 'center', mt: 1 }}>
            <Button variant="outlined" startIcon={<AddOutlined />} onClick={() => setAdding(true)}>Add camera</Button>
          </Box>
        </Paper>
      )) : (
        <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: columns }}>
          {cameras.map((c) => <CameraTile key={c.id} camera={c} onChanged={refresh} />)}
          <Box component="button" type="button" onClick={() => setAdding(true)} aria-label="Add camera"
            sx={{ all: 'unset', cursor: 'pointer', minHeight: 160, borderRadius: 1, border: `1px dashed ${tokens.borderStrong}`, display: 'flex',
              flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 1, color: 'text.secondary',
              '&:hover, &:focus-visible': { borderColor: tokens.accent, color: tokens.accent } }}>
            <AddOutlined /><Typography variant="body2">Add camera</Typography>
          </Box>
        </Box>
      )}
      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1.5 }}>
        {totals?.syncSpreadMs != null && `${totals.live} live cameras · newest frames captured within ${totals.syncSpreadMs.toFixed(0)} ms of each other. `}
        Delay = time from capture to the annotated frame being ready. Frames are processed in memory and never stored; track numbers are anonymous and reset when a camera restarts.
      </Typography>
      <AddCameraDialog open={adding} onClose={() => setAdding(false)} onAdded={refresh} count={cameras.length} />
    </>
  )
}
