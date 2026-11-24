import { fireEvent, render, screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import { ZoneDrawLayer } from '../components/ZoneDrawLayer'

it('converts clicks to image coordinates, allowing for letterboxing, and ignores clicks on the bars', () => {
  const onAdd = vi.fn()
  render(<ZoneDrawLayer resolution={[1280, 720]} points={[]} onAdd={onAdd} />)
  const layer = screen.getByRole('application')
  // a 1000 x 1000 box shows a 16:9 image 1000 x 562.5, with 218.75 px bars above and below
  layer.getBoundingClientRect = () => ({ left: 0, top: 0, width: 1000, height: 1000, right: 1000, bottom: 1000, x: 0, y: 0, toJSON: () => ({}) })
  fireEvent.click(layer, { clientX: 500, clientY: 500 })
  expect(onAdd).toHaveBeenLastCalledWith([0.5, 0.5])
  fireEvent.click(layer, { clientX: 250, clientY: 218.75 + 562.5 * 0.25 })
  expect(onAdd).toHaveBeenLastCalledWith([0.25, 0.25])
  fireEvent.click(layer, { clientX: 500, clientY: 100 }) // on the black bar: not part of the image
  expect(onAdd).toHaveBeenCalledTimes(2)
})
