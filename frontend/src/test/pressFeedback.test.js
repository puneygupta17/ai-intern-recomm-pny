/** A light tap must show the pressed look for a moment, although press and release come together. */
import { fireEvent } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { PRESS_MS, startPressFeedback } from '../utils/pressFeedback.js'

let stop
beforeEach(() => {
  vi.useFakeTimers()
  document.body.innerHTML = '<button id="b"><span id="in">Save</span></button><button id="off" disabled>Off</button>'
  stop = startPressFeedback()
})
afterEach(() => { stop(); vi.useRealTimers(); document.body.innerHTML = '' })

const el = (id) => document.getElementById(id)
const pressed = (id) => el(id).hasAttribute('data-pressed')

it('stays pressed after the release, then goes back', () => {
  fireEvent.pointerDown(el('in'))
  fireEvent.pointerUp(el('in'))
  expect(pressed('b')).toBe(true)
  vi.advanceTimersByTime(PRESS_MS)
  expect(pressed('b')).toBe(false)
})

it('a second tap starts the time again', () => {
  fireEvent.pointerDown(el('b'))
  vi.advanceTimersByTime(PRESS_MS - 10)
  fireEvent.pointerDown(el('b'))
  vi.advanceTimersByTime(PRESS_MS - 10)
  expect(pressed('b')).toBe(true)
})

it('ignores a disabled button and the right mouse button', () => {
  fireEvent.pointerDown(el('off'))
  fireEvent.pointerDown(el('b'), { button: 2 })
  expect(pressed('off') || pressed('b')).toBe(false)
})
