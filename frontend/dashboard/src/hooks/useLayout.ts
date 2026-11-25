import { useCallback, useState } from 'react'

/**
 * A page layout the viewer can rearrange: section order, collapsed sections and one size setting.
 * Remembered in this browser only (localStorage); a blocked or empty store falls back to the default.
 */
export interface Layout<S extends string> {
  order: S[]
  collapsed: S[]
  size: 'S' | 'M' | 'L'
}

function read<S extends string>(key: string, fallback: Layout<S>): Layout<S> {
  try {
    const raw = JSON.parse(localStorage.getItem(key) ?? 'null') as Partial<Layout<S>> | null
    if (!raw || !Array.isArray(raw.order)) return fallback
    // keep only known sections, then add any new ones (a later version may add sections)
    const order = raw.order.filter((s) => fallback.order.includes(s))
    for (const s of fallback.order) if (!order.includes(s)) order.push(s)
    return {
      order,
      collapsed: (raw.collapsed ?? []).filter((s) => fallback.order.includes(s)),
      size: raw.size === 'S' || raw.size === 'L' ? raw.size : 'M',
    }
  } catch {
    return fallback
  }
}

export function useLayout<S extends string>(key: string, fallback: Layout<S>) {
  const [layout, setLayout] = useState<Layout<S>>(() => read(key, fallback))
  const save = useCallback((next: Layout<S>) => {
    setLayout(next)
    try { localStorage.setItem(key, JSON.stringify(next)) } catch { /* private window: layout lasts this visit */ }
  }, [key])
  const move = (s: S, by: -1 | 1) => {
    const order = [...layout.order]
    const i = order.indexOf(s), j = i + by
    if (j < 0 || j >= order.length) return
    ;[order[i], order[j]] = [order[j], order[i]]
    save({ ...layout, order })
  }
  const toggle = (s: S) => save({
    ...layout, collapsed: layout.collapsed.includes(s) ? layout.collapsed.filter((c) => c !== s) : [...layout.collapsed, s],
  })
  const setSize = (size: Layout<S>['size']) => save({ ...layout, size })
  const reset = () => save(fallback)
  return { layout, move, toggle, setSize, reset }
}
