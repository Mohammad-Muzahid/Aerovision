import Box from '@mui/material/Box'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'
import Typography from '@mui/material/Typography'
import { useEffect, useMemo, useRef, useState } from 'react'
import type { Occupancy } from '../api/types'
import { SERIES } from '../theme/series'
import { tokens } from '../theme/tokens'

const H = 240
const PAD = { top: 12, right: 16, bottom: 26, left: 36 }
const time = (iso: string, seconds: boolean) =>
  new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', ...(seconds ? { second: '2-digit' } : {}) })

/**
 * People inside each zone over the last hour, one line per zone. Colour follows the zone (its position in the
 * zone list, which is creation order), never its rank. Gaps mean the zone's camera was not live.
 */
export function OccupancyChart({ data, emptyText }: { data: Occupancy; emptyText?: string }) {
  const wrap = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(600)
  const [hover, setHover] = useState<number | null>(null)
  const [view, setView] = useState<'chart' | 'table'>('chart')

  useEffect(() => {
    const el = wrap.current
    if (!el || typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(([e]) => setWidth(Math.max(280, e.contentRect.width)))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  const zones = data.zones.slice(0, SERIES.length)
  const samples = data.samples
  const maxY = useMemo(() => {
    let m = 1
    for (const s of samples) for (const z of zones) { const v = s[z.id]; if (typeof v === 'number') m = Math.max(m, v) }
    return Math.max(4, Math.ceil(m * 1.2))
  }, [samples, zones])

  if (samples.length < 2) {
    return (
      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', py: 6, textAlign: 'center' }}>
        {emptyText ?? `The chart fills in as samples arrive (one every ${data.sample_seconds} s while the API runs).`}
      </Typography>
    )
  }

  const iw = width - PAD.left - PAD.right
  const ih = H - PAD.top - PAD.bottom
  const x = (i: number) => PAD.left + (i / (samples.length - 1)) * iw
  const y = (v: number) => PAD.top + ih - (v / maxY) * ih
  const ticks = Array.from({ length: 5 }, (_, i) => Math.round((maxY / 4) * i))
  const xTicks = [0, Math.floor((samples.length - 1) / 2), samples.length - 1]
  // under ten minutes of history, minutes alone would repeat: show seconds too
  const shortSpan = new Date(samples[samples.length - 1].at).getTime() - new Date(samples[0].at).getTime() < 600_000

  const path = (id: string) => {
    let d = ''
    let pen = false
    samples.forEach((s, i) => {
      const v = s[id]
      if (typeof v !== 'number') { pen = false; return }
      d += `${pen ? 'L' : 'M'}${x(i).toFixed(1)},${y(v).toFixed(1)}`
      pen = true
    })
    return d
  }

  const onMove = (e: React.MouseEvent<SVGRectElement>) => {
    const r = e.currentTarget.getBoundingClientRect()
    const i = Math.round(((e.clientX - r.left) / r.width) * (samples.length - 1))
    setHover(Math.min(samples.length - 1, Math.max(0, i)))
  }

  const legend = (
    <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 2, mb: 1 }} aria-label="Legend">
      {zones.map((z, i) => (
        <Box key={z.id} sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.75 }}>
          <Box sx={{ width: 14, height: 2, borderRadius: 1, bgcolor: SERIES[i] }} />
          <Typography variant="caption" color="text.secondary">{z.name}</Typography>
        </Box>
      ))}
    </Box>
  )

  return (
    <Box ref={wrap}>
      <Box sx={{ display: 'flex', alignItems: 'flex-start', gap: 2 }}>
        <Box sx={{ flex: 1, minWidth: 0 }}>{zones.length > 1 && legend}</Box>
        <ToggleButtonGroup size="small" exclusive value={view} onChange={(_, v) => v && setView(v)} aria-label="View">
          <ToggleButton value="chart">Chart</ToggleButton>
          <ToggleButton value="table">Table</ToggleButton>
        </ToggleButtonGroup>
      </Box>
      {view === 'table' ? (
        <Box sx={{ maxHeight: H, overflow: 'auto', mt: 1 }}>
          <Box component="table" sx={{ width: '100%', borderCollapse: 'collapse', fontSize: 12, fontFamily: tokens.fontMono,
            '& th, & td': { textAlign: 'right', px: 1, py: 0.5, borderBottom: `1px solid ${tokens.border}` },
            '& th:first-of-type, & td:first-of-type': { textAlign: 'left' }, '& th': { color: tokens.textMuted, fontWeight: 500 } }}>
            <thead><tr><th>Time</th>{zones.map((z) => <th key={z.id}>{z.name}</th>)}</tr></thead>
            <tbody>
              {[...samples].reverse().map((s) => (
                <tr key={s.at}><td>{new Date(s.at).toLocaleTimeString()}</td>
                  {zones.map((z) => <td key={z.id}>{typeof s[z.id] === 'number' ? s[z.id] : '—'}</td>)}</tr>
              ))}
            </tbody>
          </Box>
        </Box>
      ) : (
        <Box sx={{ position: 'relative' }}>
          <svg width={width} height={H} role="img" aria-label="People in each zone over the last hour">
            {ticks.map((t) => (
              <g key={t}>
                <line x1={PAD.left} x2={width - PAD.right} y1={y(t)} y2={y(t)} stroke={tokens.border} />
                <text x={PAD.left - 8} y={y(t) + 4} textAnchor="end" fontSize={11} fill={tokens.textFaint} fontFamily={tokens.fontMono}>{t}</text>
              </g>
            ))}
            {xTicks.map((i) => (
              <text key={i} x={x(i)} y={H - 6} textAnchor={i === 0 ? 'start' : i === samples.length - 1 ? 'end' : 'middle'}
                fontSize={11} fill={tokens.textFaint} fontFamily={tokens.fontMono}>{time(samples[i].at, shortSpan)}</text>
            ))}
            {zones.map((z, i) => (
              <path key={z.id} d={path(z.id)} fill="none" stroke={SERIES[i]} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
            ))}
            {hover !== null && (
              <g>
                <line x1={x(hover)} x2={x(hover)} y1={PAD.top} y2={PAD.top + ih} stroke={tokens.borderStrong} />
                {zones.map((z, i) => {
                  const v = samples[hover][z.id]
                  return typeof v === 'number'
                    ? <circle key={z.id} cx={x(hover)} cy={y(v)} r={4} fill={SERIES[i]} stroke={tokens.surface} strokeWidth={2} />
                    : null
                })}
              </g>
            )}
            <rect x={PAD.left} y={PAD.top} width={iw} height={ih} fill="transparent" onMouseMove={onMove} onMouseLeave={() => setHover(null)} />
          </svg>
          {hover !== null && (
            <Box sx={{ position: 'absolute', top: 8, left: Math.min(x(hover) + 12, width - 190), width: 178, pointerEvents: 'none',
              p: 1, borderRadius: 1, bgcolor: tokens.surfaceRaised, border: `1px solid ${tokens.borderStrong}` }}>
              <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 0.5 }}>
                {new Date(samples[hover].at).toLocaleTimeString()}
              </Typography>
              {zones.map((z, i) => (
                <Box key={z.id} sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                  <Box sx={{ width: 8, height: 8, borderRadius: '2px', bgcolor: SERIES[i], flexShrink: 0 }} />
                  <Typography variant="caption" noWrap sx={{ flex: 1 }}>{z.name}</Typography>
                  <Typography variant="caption" sx={{ fontFamily: tokens.fontMono, fontWeight: 600 }}>
                    {typeof samples[hover][z.id] === 'number' ? samples[hover][z.id] : '—'}
                  </Typography>
                </Box>
              ))}
            </Box>
          )}
        </Box>
      )}
    </Box>
  )
}
