import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'
import Typography from '@mui/material/Typography'
import LaptopMacOutlined from '@mui/icons-material/LaptopMacOutlined'
import MovieOutlined from '@mui/icons-material/MovieOutlined'
import PhoneAndroidOutlined from '@mui/icons-material/PhoneAndroidOutlined'
import { useState } from 'react'
import { api } from '../api/client'
import type { CameraCreate } from '../api/types'
import { PHONE_APPS, phoneUrl, type PhoneApp } from '../config/phoneApps'
import { tokens } from '../theme/tokens'

type Choice = 'computer' | 'phone' | 'file'

export function AddCameraDialog({ open, onClose, onAdded, count }: {
  open: boolean
  onClose: () => void
  onAdded: () => void
  /** cameras already added, to suggest a name */
  count: number
}) {
  const [choice, setChoice] = useState<Choice>('computer')
  const [name, setName] = useState('')
  const [index, setIndex] = useState('0')
  const [app, setApp] = useState<PhoneApp>('ipwebcam')
  const [ip, setIp] = useState('')
  const [custom, setCustom] = useState('')
  const [file, setFile] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const defaultName = choice === 'computer' ? 'Mac camera' : choice === 'phone' ? `Phone ${count + 1}` : 'Recorded clip'
  const url = phoneUrl(app, ip, custom)
  const body: CameraCreate | null =
    choice === 'computer' ? { name: name || defaultName, kind: 'webcam', target: index }
      : choice === 'phone' ? (url ? { name: name || defaultName, kind: 'stream', target: url } : null)
        : file.trim() ? { name: name || defaultName, kind: 'file', target: file.trim() } : null

  const submit = async () => {
    if (!body) return
    setBusy(true)
    setError(null)
    try {
      await api.addCamera(body)
      onAdded()
      onClose()
      setName('')
      setIp('')
      setCustom('')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not add the camera')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog open={open} onClose={onClose} fullWidth maxWidth="sm">
      <DialogTitle>Add a camera</DialogTitle>
      <DialogContent sx={{ display: 'grid', gap: 2.5, pt: '8px !important' }}>
        <ToggleButtonGroup exclusive fullWidth value={choice} onChange={(_, v: Choice | null) => v && setChoice(v)} size="small">
          <ToggleButton value="computer"><LaptopMacOutlined sx={{ mr: 1, fontSize: 18 }} />This computer</ToggleButton>
          <ToggleButton value="phone"><PhoneAndroidOutlined sx={{ mr: 1, fontSize: 18 }} />Android phone</ToggleButton>
          <ToggleButton value="file"><MovieOutlined sx={{ mr: 1, fontSize: 18 }} />Video file</ToggleButton>
        </ToggleButtonGroup>

        <TextField label="Name" placeholder={defaultName} value={name} onChange={(e) => setName(e.target.value)}
          slotProps={{ htmlInput: { maxLength: 40 } }} size="small" />

        {choice === 'computer' && (
          <>
            <TextField select label="Camera" value={index} onChange={(e) => setIndex(e.target.value)} size="small">
              <MenuItem value="0">Built-in camera (0)</MenuItem>
              <MenuItem value="1">Second camera (1)</MenuItem>
              <MenuItem value="2">Third camera (2)</MenuItem>
            </TextField>
            <Typography variant="caption" color="text.secondary">
              The first time, macOS asks for camera permission for the app that runs the API (for example Terminal).
              If it was refused, allow it in System Settings → Privacy &amp; Security → Camera, then restart the API.
            </Typography>
          </>
        )}

        {choice === 'phone' && (
          <>
            <Box sx={{ p: 1.5, borderRadius: 1, bgcolor: tokens.accentSoft, border: `1px solid ${tokens.border}` }}>
              <Typography variant="caption" component="div" sx={{ lineHeight: 1.7 }}>
                1. Connect the phone to the <b>same Wi-Fi</b> as this computer.<br />
                2. Install <b>IP Webcam</b> or <b>DroidCam</b> from the Play Store.<br />
                3. {PHONE_APPS[app].hint}<br />
                4. Enter the phone's Wi-Fi address below (for example 192.168.1.23).
              </Typography>
            </Box>
            <TextField select label="Phone app" value={app} onChange={(e) => setApp(e.target.value as PhoneApp)} size="small">
              {Object.entries(PHONE_APPS).map(([k, v]) => <MenuItem key={k} value={k}>{v.label}</MenuItem>)}
            </TextField>
            {app === 'custom' ? (
              <TextField label="Stream address" placeholder="http://192.168.1.23:8080/video" value={custom}
                onChange={(e) => setCustom(e.target.value)} size="small" />
            ) : (
              <TextField label="Phone IP address" placeholder="192.168.1.23" value={ip} onChange={(e) => setIp(e.target.value)}
                size="small" error={ip !== '' && !url} helperText={url ? `Will connect to ${url}` : ip ? 'Four numbers separated by dots' : ' '} />
            )}
          </>
        )}

        {choice === 'file' && (
          <TextField label="Video file path" placeholder="/Users/you/Movies/terminal.mp4" value={file}
            onChange={(e) => setFile(e.target.value)} size="small"
            helperText="A file on the computer that runs the API (.mp4, .mov, .avi, .mkv). It plays in a loop." />
        )}

        {error && <Alert severity="error" variant="outlined">{error}</Alert>}
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={onClose} color="inherit">Cancel</Button>
        <Button variant="contained" onClick={() => void submit()} disabled={!body || busy}>
          {busy ? 'Adding…' : 'Add camera'}
        </Button>
      </DialogActions>
    </Dialog>
  )
}
