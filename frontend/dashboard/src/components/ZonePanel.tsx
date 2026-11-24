import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import IconButton from '@mui/material/IconButton'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import AddOutlined from '@mui/icons-material/AddOutlined'
import DeleteOutlineOutlined from '@mui/icons-material/DeleteOutlineOutlined'
import PentagonOutlined from '@mui/icons-material/PentagonOutlined'
import { useState } from 'react'
import { api } from '../api/client'
import type { Zone, ZoneKind } from '../api/types'
import { formatSeconds, ZONE_KIND_LABEL } from '../hooks/useZones'
import { tokens } from '../theme/tokens'
import { EmptyState } from './EmptyState'
import { ZoneLevelPill } from './ZoneLevelPill'

/** Zones of one camera, with live counts, and the controls to draw a new one. */
export function ZonePanel({ cameraId, zones, drawing, points, canDraw, onStartDrawing, onCancel, onSaved }: {
  cameraId: string
  zones: Zone[]
  drawing: boolean
  points: [number, number][]
  canDraw: boolean
  onStartDrawing: () => void
  onCancel: () => void
  onSaved: () => void
}) {
  const [name, setName] = useState('')
  const [kind, setKind] = useState<ZoneKind>('queue')
  const [capacity, setCapacity] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const cap = capacity.trim() === '' ? null : Number(capacity)
  const capOk = cap === null || (Number.isInteger(cap) && cap >= 1)
  const save = async () => {
    setBusy(true)
    setError(null)
    try {
      await api.addZone({ camera_id: cameraId, name: name.trim() || `${ZONE_KIND_LABEL[kind]} ${zones.length + 1}`, kind, points, capacity: cap })
      setName('')
      setCapacity('')
      onSaved()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not save the zone')
    } finally {
      setBusy(false)
    }
  }
  const remove = async (z: Zone) => {
    if (!window.confirm(`Delete zone “${z.name}”? Its counts are discarded.`)) return
    await api.deleteZone(z.id).catch(() => undefined)
    onSaved()
  }

  if (drawing) {
    return (
      <Box sx={{ display: 'grid', gap: 1.5 }}>
        <Typography variant="caption" color="text.secondary">
          Click the corners of the area on the image, for example the floor of a queue. People count as inside when their
          feet are inside the shape.
        </Typography>
        <TextField size="small" label="Zone name" placeholder={`${ZONE_KIND_LABEL[kind]} ${zones.length + 1}`} value={name}
          onChange={(e) => setName(e.target.value)} slotProps={{ htmlInput: { maxLength: 40 } }} />
        <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1.5 }}>
          <TextField select size="small" label="Type" value={kind} onChange={(e) => setKind(e.target.value as ZoneKind)}>
            {Object.entries(ZONE_KIND_LABEL).map(([k, v]) => <MenuItem key={k} value={k}>{v}</MenuItem>)}
          </TextField>
          <TextField size="small" label="Capacity (people)" placeholder="No limit" value={capacity}
            onChange={(e) => setCapacity(e.target.value.replace(/[^0-9]/g, ''))} error={!capOk}
            slotProps={{ htmlInput: { inputMode: 'numeric' } }} />
        </Box>
        {error && <Alert severity="error" variant="outlined">{error}</Alert>}
        <Box sx={{ display: 'flex', gap: 1, justifyContent: 'flex-end' }}>
          <Button color="inherit" onClick={onCancel}>Cancel</Button>
          <Button variant="contained" disabled={points.length < 3 || !capOk || busy} onClick={() => void save()}>
            {busy ? 'Saving…' : 'Finish'}
          </Button>
        </Box>
      </Box>
    )
  }

  return (
    <Box sx={{ display: 'grid', gap: 1.5 }}>
      {zones.length === 0 ? (
        <EmptyState icon={PentagonOutlined} title="No zones on this camera"
          detail="Draw an area such as a queue or a gate to count the people in it and how long they wait." />
      ) : zones.map((z) => (
        <Box key={z.id} sx={{ p: 1.5, borderRadius: 1, border: `1px solid ${tokens.border}`, display: 'grid', gap: 1 }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            <Box sx={{ minWidth: 0, flex: 1 }}>
              <Typography variant="h3" noWrap>{z.name}</Typography>
              <Typography variant="caption" color="text.secondary">
                {ZONE_KIND_LABEL[z.kind]} · {z.capacity ? `capacity ${z.capacity}` : 'no capacity set'}
              </Typography>
            </Box>
            <ZoneLevelPill level={z.stats ? z.stats.level : 'offline'} />
            <Tooltip title="Delete zone">
              <IconButton size="small" aria-label={`Delete zone ${z.name}`} onClick={() => void remove(z)}>
                <DeleteOutlineOutlined fontSize="small" />
              </IconButton>
            </Tooltip>
          </Box>
          <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 1 }}>
            {[
              ['Inside now', z.stats ? String(z.stats.occupancy) : '—'],
              ['Average stay', z.stats ? formatSeconds(z.stats.mean_dwell_seconds) : '—'],
              ['In / out', z.stats ? `${z.stats.entries} / ${z.stats.exits}` : '—'],
            ].map(([k, v]) => (
              <Box key={k}>
                <Typography variant="overline" color="text.secondary" sx={{ display: 'block', lineHeight: 1.6 }}>{k}</Typography>
                <Typography sx={{ fontFamily: tokens.fontMono, fontSize: 14, fontWeight: 600 }}>{v}</Typography>
              </Box>
            ))}
          </Box>
        </Box>
      ))}
      <Tooltip title={canDraw ? '' : 'The camera must be live to draw on it'}>
        <span>
          <Button fullWidth variant="outlined" startIcon={<AddOutlined />} disabled={!canDraw} onClick={onStartDrawing}>
            Draw zone
          </Button>
        </span>
      </Tooltip>
    </Box>
  )
}
