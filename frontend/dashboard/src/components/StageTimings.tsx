import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { CameraStats } from '../api/types'
import { tokens } from '../theme/tokens'

// The order frames flow through the pipeline. "Tracking" is derived: the time track() took beyond the
// three stages YOLO itself reports.
const STAGES: { key: string; label: string }[] = [
  { key: 'preprocess', label: 'Pre-process' },
  { key: 'inference', label: 'Inference' },
  { key: 'postprocess', label: 'Post-process (NMS)' },
  { key: 'tracking', label: 'Tracking (ByteTrack)' },
  { key: 'draw', label: 'Draw overlay' },
  { key: 'encode', label: 'JPEG encode' },
]

const fmt = (v: number | null | undefined) => (v === null || v === undefined ? '—' : v < 10 ? v.toFixed(2) : v.toFixed(1))

/** Measured per-stage time, rolling mean over the last 60 frames. */
export function StageTimings({ stats }: { stats: CameraStats | null }) {
  const values = STAGES.map((s) => stats?.stage_ms[s.key] ?? null)
  const total = values.reduce<number>((a, v) => a + (v ?? 0), 0)
  const max = Math.max(1, ...values.map((v) => v ?? 0))
  return (
    <Box sx={{ display: 'grid', gap: 1.25 }}>
      {STAGES.map((s, i) => {
        const v = values[i]
        return (
          <Box key={s.key} sx={{ display: 'grid', gridTemplateColumns: '150px 1fr 64px', alignItems: 'center', gap: 1.5 }}>
            <Typography variant="caption" color="text.secondary" noWrap>{s.label}</Typography>
            <Box sx={{ height: 8, bgcolor: tokens.border, borderRadius: 1, overflow: 'hidden' }}>
              <Box sx={{ height: '100%', width: `${v === null ? 0 : Math.max(2, (v / max) * 100)}%`, bgcolor: tokens.accent,
                borderRadius: '0 4px 4px 0', transition: 'width .4s' }} />
            </Box>
            <Typography variant="caption" sx={{ fontFamily: tokens.fontMono, textAlign: 'right' }}>{fmt(v)} ms</Typography>
          </Box>
        )
      })}
      <Box sx={{ display: 'flex', justifyContent: 'space-between', borderTop: 1, borderColor: 'divider', pt: 1 }}>
        <Typography variant="caption" color="text.secondary">Total per frame</Typography>
        <Typography variant="caption" sx={{ fontFamily: tokens.fontMono, fontWeight: 600 }}>{stats ? `${fmt(total)} ms` : '—'}</Typography>
      </Box>
    </Box>
  )
}
