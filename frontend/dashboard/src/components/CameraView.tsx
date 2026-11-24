import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import VideocamOffOutlined from '@mui/icons-material/VideocamOffOutlined'
import { cameraStreamUrl } from '../api/client'
import type { Camera } from '../api/types'
import { tokens } from '../theme/tokens'
import { CameraStatePill } from './CameraStatePill'

/** The annotated live stream (MJPEG straight into an <img>), with the camera's state and any error on top. */
export function CameraView({ camera, rounded = true }: { camera: Camera; rounded?: boolean }) {
  const state = camera.enabled ? (camera.stats?.state ?? 'starting') : 'off'
  const live = state === 'live'
  return (
    <Box sx={{ position: 'relative', aspectRatio: '16 / 9', bgcolor: '#05080F', borderRadius: rounded ? 1 : 0, overflow: 'hidden' }}>
      {camera.enabled && (
        <Box component="img" src={cameraStreamUrl(camera.id)} alt={`Live view of ${camera.name} with detections`}
          sx={{ position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'contain', opacity: live ? 1 : 0.25 }} />
      )}
      {!live && (
        <Box sx={{ position: 'absolute', inset: 0, display: 'grid', placeItems: 'center', textAlign: 'center', p: 3 }}>
          <Box>
            <VideocamOffOutlined sx={{ color: tokens.textFaint, fontSize: 30, mb: 1 }} />
            <Typography variant="h3">
              {state === 'off' ? 'Camera switched off' : state === 'reconnecting' ? 'Waiting for the camera' : 'Starting…'}
            </Typography>
            {camera.stats?.last_error && (
              <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 0.5, maxWidth: 420 }}>
                {camera.stats.last_error}
              </Typography>
            )}
          </Box>
        </Box>
      )}
      <Box sx={{ position: 'absolute', top: 10, left: 10 }}><CameraStatePill state={state} /></Box>
    </Box>
  )
}
