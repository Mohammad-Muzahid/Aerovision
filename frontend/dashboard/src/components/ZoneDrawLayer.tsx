import Box from '@mui/material/Box'
import { useRef } from 'react'
import { tokens } from '../theme/tokens'

const EDGE_SNAP = 0.04 // within 4 % of an edge

/**
 * A transparent layer over the live view for drawing a zone: each click adds a corner. Clicks are converted to
 * normalised image coordinates (0 to 1), allowing for the letterboxing of `object-fit: contain`.
 */
export function ZoneDrawLayer({ resolution, points, onAdd }: {
  resolution: [number, number]
  points: [number, number][]
  onAdd: (p: [number, number]) => void
}) {
  const ref = useRef<HTMLDivElement>(null)
  const [iw, ih] = resolution

  const toImage = (clientX: number, clientY: number): [number, number] | null => {
    const r = ref.current?.getBoundingClientRect()
    if (!r) return null
    const scale = Math.min(r.width / iw, r.height / ih)
    const w = iw * scale, h = ih * scale
    const x = (clientX - r.left - (r.width - w) / 2) / w
    const y = (clientY - r.top - (r.height - h) / 2) / h
    if (x < 0 || x > 1 || y < 0 || y > 1) return null
    // a click near an edge snaps onto it: people whose feet are cut off stand on the image's bottom edge
    const snap = (v: number) => (v < EDGE_SNAP ? 0 : v > 1 - EDGE_SNAP ? 1 : Math.round(v * 10000) / 10000)
    return [snap(x), snap(y)]
  }

  return (
    <Box ref={ref} role="application" aria-label="Click on the image to add zone corners"
      onClick={(e) => { const p = toImage(e.clientX, e.clientY); if (p) onAdd(p) }}
      sx={{ position: 'absolute', inset: 0, cursor: 'crosshair', zIndex: 2 }}>
      <Box component="svg" viewBox={`0 0 ${iw} ${ih}`} preserveAspectRatio="xMidYMid meet"
        sx={{ position: 'absolute', inset: 0, width: '100%', height: '100%', pointerEvents: 'none' }}>
        {points.length > 1 && (
          <polygon points={points.map(([x, y]) => `${x * iw},${y * ih}`).join(' ')}
            fill={tokens.accentSoft} stroke={tokens.accent} strokeWidth={Math.max(2, iw / 400)} strokeDasharray="8 6" />
        )}
        {points.map(([x, y], i) => (
          <circle key={i} cx={x * iw} cy={y * ih} r={Math.max(5, iw / 160)} fill={tokens.accent} stroke="#05080F" strokeWidth={2} />
        ))}
      </Box>
      <Box sx={{ position: 'absolute', bottom: 10, left: '50%', transform: 'translateX(-50%)', px: 1.5, py: 0.5,
        borderRadius: 1, bgcolor: 'rgba(10,16,28,0.85)', fontSize: 12, color: tokens.text, pointerEvents: 'none' }}>
        {points.length < 3 ? `Click to add corners (${points.length} of at least 3)` : `${points.length} corners · press Finish when done`}
      </Box>
    </Box>
  )
}
