import { useCallback, useState } from 'react'
import { api } from '../api/client'
import type { Camera } from '../api/types'
import { usePolling } from './usePolling'

/** Camera list with live statistics, refreshed every second. `refresh` re-reads right after a change. */
export function useCameras(intervalMs = 1000) {
  const [nonce, setNonce] = useState(0)
  const polled = usePolling((s) => api.cameras(s), intervalMs, nonce)
  const refresh = useCallback(() => setNonce((n) => n + 1), [])
  return { ...polled, cameras: polled.data ?? [], refresh }
}

function mean(values: (number | null | undefined)[]): number | null {
  const v = values.filter((x): x is number => typeof x === 'number')
  return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null
}

function spread(values: (number | null | undefined)[]): number | null {
  const v = values.filter((x): x is number => typeof x === 'number')
  return v.length < 2 ? null : (Math.max(...v) - Math.min(...v)) * 1000
}

/** Totals across cameras that are live right now. Null when nothing is live (shown as a dash, not 0). */
export function liveTotals(cameras: Camera[]) {
  const live = cameras.filter((c) => c.stats?.state === 'live')
  if (live.length === 0) return null
  const sum = (f: (c: Camera) => number | null | undefined) => live.reduce((a, c) => a + (f(c) ?? 0), 0)
  const frameMs = live.map((c) => {
    const s = c.stats!.stage_ms
    return (s.detect_track_total ?? 0) + (s.draw ?? 0) + (s.encode ?? 0)
  })
  return {
    live: live.length,
    people: sum((c) => c.stats!.counts.person),
    luggage: sum((c) => (c.stats!.counts.suitcase ?? 0) + (c.stats!.counts.backpack ?? 0) + (c.stats!.counts.handbag ?? 0)),
    fps: sum((c) => c.stats!.processed_fps),
    frameMs: frameMs.reduce((a, b) => a + b, 0) / frameMs.length,
    delayMs: mean(live.map((c) => c.stats!.stage_ms.end_to_end)),
    /** how far apart the cameras' newest frames were captured; null with fewer than two live cameras */
    syncSpreadMs: live.length < 2 ? null : spread(live.map((c) => c.stats!.last_frame_at)),
  }
}
