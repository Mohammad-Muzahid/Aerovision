import Box from '@mui/material/Box'
import MenuItem from '@mui/material/MenuItem'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import TextField from '@mui/material/TextField'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import SpeedOutlined from '@mui/icons-material/SpeedOutlined'
import { useState } from 'react'
import { api } from '../api/client'
import type { BenchRow } from '../api/types'
import { EmptyState } from '../components/EmptyState'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { useCameras } from '../hooks/useCameras'
import { usePolling } from '../hooks/usePolling'
import { tokens } from '../theme/tokens'

const FORMAT_LABEL: Record<string, string> = {
  'torch-mps': 'PyTorch · Apple GPU (MPS)', 'torch-cpu': 'PyTorch · CPU', onnx: 'ONNX Runtime · CPU',
  coreml: 'Core ML', tensorrt: 'TensorRT · NVIDIA',
}
const CLASSES = ['person', 'backpack', 'handbag', 'suitcase'] as const
const f = (v: number | null | undefined, d = 1) => (v == null ? '—' : v.toFixed(d))

function LatencyBars({ rows }: { rows: BenchRow[] }) {
  const ok = rows.filter((r) => r.status === 'ok' && r.latency_ms).sort((a, b) => a.latency_ms!.median - b.latency_ms!.median)
  const max = Math.max(1, ...ok.map((r) => r.latency_ms!.p90))
  if (!ok.length) return <Typography variant="caption" color="text.secondary">No successful runs in this benchmark.</Typography>
  return (
    <Box sx={{ display: 'grid', gap: 1 }} role="list" aria-label="Median time per frame, fastest first">
      {ok.map((r) => (
        <Tooltip key={`${r.model}-${r.image_size}-${r.format}`} placement="top"
          title={`median ${r.latency_ms!.median} ms · p90 ${r.latency_ms!.p90} ms · ${r.fps} FPS`}>
          <Box role="listitem" sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '260px 1fr 70px' }, gap: { xs: 0.25, md: 1.5 }, alignItems: 'center' }}>
            <Typography variant="caption" noWrap>{r.model} · {r.image_size} · {FORMAT_LABEL[r.format] ?? r.format}</Typography>
            <Box sx={{ position: 'relative', height: 10, borderRadius: 1, bgcolor: tokens.border }}>
              <Box sx={{ position: 'absolute', inset: 0, width: `${(100 * r.latency_ms!.median) / max}%`, bgcolor: tokens.accent, borderRadius: '0 4px 4px 0' }} />
              <Box sx={{ position: 'absolute', top: -2, bottom: -2, left: `${(100 * r.latency_ms!.p90) / max}%`, width: 2, bgcolor: tokens.textMuted }} />
            </Box>
            <Typography variant="caption" sx={{ fontFamily: tokens.fontMono, textAlign: { md: 'right' } }}>{r.latency_ms!.median} ms</Typography>
          </Box>
        </Tooltip>
      ))}
      <Typography variant="caption" color="text.secondary">Bar: median time per frame. Tick: 90th percentile. Shorter is faster.</Typography>
    </Box>
  )
}

export function ModelPerformance() {
  const current = usePolling((s) => api.currentModel(s), 30000)
  const bench = usePolling((s) => api.benchmarks(s), 30000)
  const { cameras } = useCameras(2000)
  const [pick, setPick] = useState<string | null>(null)
  const runs = bench.data ?? []
  const run = runs.find((r) => r.id === pick) ?? runs[0]
  const live = cameras.filter((c) => c.stats?.state === 'live')
  const m = current.data

  return (
    <>
      <PageHeader title="Model Performance" purpose="How fast and how accurate the models are on this machine. Every number here was measured."
        action={runs.length > 1 && run && (
          <TextField select size="small" label="Benchmark run" value={run.id} onChange={(e) => setPick(e.target.value)} sx={{ minWidth: 220 }}>
            {runs.map((r) => <MenuItem key={r.id} value={r.id}>{new Date(r.started_at).toLocaleString()}</MenuItem>)}
          </TextField>
        )} />
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', lg: 'minmax(0, 1fr) minmax(0, 2fr)' }, mb: 2 }}>
        <Panel title="In use now" subtitle="From the API's settings">
          <Box component="dl" sx={{ m: 0, display: 'grid', gridTemplateColumns: 'auto 1fr', columnGap: 3, rowGap: 1 }}>
            {([
              ['Detector', m ? `${m.detector} at ${m.image_size} px` : '—'],
              ['Confidence', m ? `people ${m.person_confidence} · luggage ${m.luggage_confidence}` : '—'],
              ['Tracker', m?.tracker ?? '—'],
              ['Re-ID', m ? (m.reid ? `${m.reid} · link ≥ ${m.reid_threshold}` : 'off') : '—'],
              ['Backend setting', m?.backend_setting.toUpperCase() ?? '—'],
            ] as const).map(([k, v]) => (
              <Box key={k} sx={{ display: 'contents' }}>
                <Typography component="dt" variant="caption" color="text.secondary">{k}</Typography>
                <Typography component="dd" sx={{ m: 0, fontFamily: tokens.fontMono, fontSize: 12 }}>{v}</Typography>
              </Box>
            ))}
          </Box>
        </Panel>
        <Panel title="Live cameras" subtitle="Measured in the running pipeline · mean of the last 60 frames" flush>
          {live.length ? (
            <Box sx={{ overflowX: 'auto' }}>
              <Table size="small">
                <TableHead><TableRow>
                  <TableCell>Camera</TableCell><TableCell align="right">Processed FPS</TableCell>
                  <TableCell align="right">Model ms</TableCell><TableCell align="right">Detect + track ms</TableCell>
                  <TableCell align="right">Capture to screen ms</TableCell><TableCell>Device</TableCell>
                </TableRow></TableHead>
                <TableBody>
                  {live.map((c) => (
                    <TableRow key={c.id}>
                      <TableCell>{c.name}</TableCell>
                      <TableCell align="right" sx={{ fontFamily: tokens.fontMono }}>{f(c.stats?.processed_fps)}</TableCell>
                      <TableCell align="right" sx={{ fontFamily: tokens.fontMono }}>{f(c.stats?.stage_ms.inference)}</TableCell>
                      <TableCell align="right" sx={{ fontFamily: tokens.fontMono }}>{f(c.stats?.stage_ms.detect_track_total)}</TableCell>
                      <TableCell align="right" sx={{ fontFamily: tokens.fontMono }}>{f(c.stats?.stage_ms.end_to_end, 0)}</TableCell>
                      <TableCell sx={{ fontFamily: tokens.fontMono }}>{c.stats?.device?.toUpperCase() ?? '—'}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </Box>
          ) : <EmptyState icon={SpeedOutlined} title="No live camera" detail="Live timings appear while a camera is streaming." />}
        </Panel>
      </Box>

      {!run ? (
        <Panel title="Benchmarks">
          <EmptyState icon={SpeedOutlined} title="No benchmark run yet"
            detail='Stop the cameras, then run "make benchmark ARGS=--accuracy" in Terminal. Results appear here.' />
        </Panel>
      ) : (
        <Box sx={{ display: 'grid', gap: 2 }}>
          <Panel title="Speed by model and backend"
            subtitle={`${run.machine.chip ?? run.machine.machine} · ${run.frames} frames at ${run.frame_size.join('×')} · torch ${run.machine.torch} · commit ${run.commit ?? '—'}`}>
            <LatencyBars rows={run.runs} />
          </Panel>
          <Panel title="All results" subtitle={run.note} flush>
            <Box sx={{ overflowX: 'auto' }}>
              <Table size="small">
                <TableHead><TableRow>
                  <TableCell>Model</TableCell><TableCell align="right">Size</TableCell><TableCell>Backend</TableCell>
                  <TableCell align="right">Median ms</TableCell><TableCell align="right">p90 ms</TableCell><TableCell align="right">FPS</TableCell>
                  <TableCell align="right">mAP50</TableCell>
                  {CLASSES.map((c) => <TableCell key={c} align="right" sx={{ textTransform: 'capitalize' }}>{c} AP50</TableCell>)}
                </TableRow></TableHead>
                <TableBody>
                  {run.runs.map((r) => (
                    <TableRow key={`${r.model}-${r.image_size}-${r.format}`} sx={{ opacity: r.status === 'ok' ? 1 : 0.6 }}>
                      <TableCell sx={{ fontFamily: tokens.fontMono }}>{r.model}</TableCell>
                      <TableCell align="right" sx={{ fontFamily: tokens.fontMono }}>{r.image_size}</TableCell>
                      <TableCell>{FORMAT_LABEL[r.format] ?? r.format}</TableCell>
                      {r.status === 'ok' ? (
                        <>
                          <TableCell align="right" sx={{ fontFamily: tokens.fontMono }}>{f(r.latency_ms?.median, 2)}</TableCell>
                          <TableCell align="right" sx={{ fontFamily: tokens.fontMono }}>{f(r.latency_ms?.p90, 2)}</TableCell>
                          <TableCell align="right" sx={{ fontFamily: tokens.fontMono }}>{f(r.fps)}</TableCell>
                          <TableCell align="right" sx={{ fontFamily: tokens.fontMono }}>{f(r.accuracy?.map50, 3)}</TableCell>
                          {CLASSES.map((c) => (
                            <TableCell key={c} align="right" sx={{ fontFamily: tokens.fontMono }}>{f(r.accuracy?.classes[c]?.ap50, 2)}</TableCell>
                          ))}
                        </>
                      ) : (
                        <TableCell colSpan={4 + CLASSES.length}>
                          <Typography variant="caption" color={r.status === 'failed' ? 'error.main' : 'text.secondary'}>
                            {r.status === 'failed' ? 'Failed: ' : 'Skipped: '}{r.reason}
                          </Typography>
                        </TableCell>
                      )}
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </Box>
          </Panel>
          {run.runs.some((r) => r.accuracy) && (
            <Typography variant="caption" color="text.secondary">
              Accuracy: {run.runs.find((r) => r.accuracy)?.accuracy?.caveat} Use it to compare rows, not as a real-world figure.
            </Typography>
          )}
        </Box>
      )}
    </>
  )
}
