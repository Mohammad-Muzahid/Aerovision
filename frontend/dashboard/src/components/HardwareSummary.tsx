import Box from '@mui/material/Box'
import Skeleton from '@mui/material/Skeleton'
import Typography from '@mui/material/Typography'
import { useSystemStatus } from '../hooks/systemStatusContext'
import { tokens } from '../theme/tokens'

const DEVICE_LABEL = { mps: 'Apple GPU (Metal / MPS)', cuda: 'NVIDIA GPU (CUDA)', cpu: 'CPU only' } as const

/** The compute hardware the API process actually detected. */
export function HardwareSummary() {
  const { hardware } = useSystemStatus()
  if (!hardware.data) return hardware.error
    ? <Typography color="error.main" variant="caption">{hardware.error}</Typography>
    : <Skeleton height={90} />
  const h = hardware.data
  const rows: [string, string][] = [
    ['Inference device', DEVICE_LABEL[h.best_device]],
    ['Backend setting', h.selected_backend.toUpperCase()],
    ['PyTorch', h.torch_installed ? h.torch_version ?? 'installed' : 'not installed'],
    ['Apple MPS', h.mps_available ? 'Available' : 'Not available'],
    ['NVIDIA CUDA', h.cuda_available ? h.cuda_devices.join(', ') : 'Not available on this machine'],
    ['Platform', `${h.system} · ${h.machine}`],
  ]
  return (
    <Box component="dl" sx={{ m: 0, display: 'grid', gridTemplateColumns: 'auto 1fr', columnGap: 3, rowGap: 1 }}>
      {rows.map(([k, v]) => (
        <Box key={k} sx={{ display: 'contents' }}>
          <Typography component="dt" variant="caption" color="text.secondary">{k}</Typography>
          <Typography component="dd" sx={{ m: 0, fontFamily: tokens.fontMono, fontSize: 12 }}>{v}</Typography>
        </Box>
      ))}
    </Box>
  )
}
