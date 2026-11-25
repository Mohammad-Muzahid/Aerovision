import { act, renderHook } from '@testing-library/react'
import { beforeEach, describe, expect, it } from 'vitest'
import { useLayout } from '../hooks/useLayout'

type S = 'a' | 'b' | 'c'
const DEFAULT = { order: ['a', 'b', 'c'] as S[], collapsed: [] as S[], size: 'M' as const }

describe('adjustable page layout', () => {
  beforeEach(() => localStorage.clear())

  it('moves, hides and resizes sections and remembers them', () => {
    const { result } = renderHook(() => useLayout<S>('t', DEFAULT))
    act(() => result.current.move('c', -1))
    act(() => result.current.toggle('a'))
    act(() => result.current.setSize('L'))
    expect(result.current.layout).toEqual({ order: ['a', 'c', 'b'], collapsed: ['a'], size: 'L' })
    const again = renderHook(() => useLayout<S>('t', DEFAULT))
    expect(again.result.current.layout.order).toEqual(['a', 'c', 'b'])
  })

  it('ignores unknown sections and adds new ones from a saved layout', () => {
    localStorage.setItem('t', JSON.stringify({ order: ['b', 'gone'], collapsed: ['gone'], size: 'XL' }))
    const { result } = renderHook(() => useLayout<S>('t', DEFAULT))
    expect(result.current.layout).toEqual({ order: ['b', 'a', 'c'], collapsed: [], size: 'M' })
  })
})
