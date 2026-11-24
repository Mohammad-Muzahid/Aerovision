import { useEffect, useRef, useState } from 'react'

export interface Polled<T> {
  data: T | null
  error: string | null
  loading: boolean
  /** round-trip time of the last successful request, in milliseconds */
  ms: number | null
  updatedAt: Date | null
}

/** Calls `fetcher` now and then every `intervalMs`, keeping the last good result if a call fails. */
export function usePolling<T>(
  fetcher: (signal: AbortSignal) => Promise<{ data: T; ms: number }>,
  intervalMs: number,
  /** change this value to fetch again at once (after the user changes something) */
  refreshKey: unknown = 0,
): Polled<T> {
  const [state, setState] = useState<Polled<T>>({ data: null, error: null, loading: true, ms: null, updatedAt: null })
  const fetcherRef = useRef(fetcher)
  fetcherRef.current = fetcher

  useEffect(() => {
    let alive = true
    let controller = new AbortController()
    const tick = async () => {
      controller.abort()
      controller = new AbortController()
      try {
        const { data, ms } = await fetcherRef.current(controller.signal)
        if (alive) setState({ data, error: null, loading: false, ms, updatedAt: new Date() })
      } catch (e) {
        if (!alive || (e instanceof DOMException && e.name === 'AbortError')) return
        setState((s) => ({ ...s, loading: false, error: e instanceof Error ? e.message : 'Request failed' }))
      }
    }
    void tick()
    const id = window.setInterval(() => void tick(), intervalMs)
    return () => {
      alive = false
      controller.abort()
      window.clearInterval(id)
    }
  }, [intervalMs, refreshKey])

  return state
}
