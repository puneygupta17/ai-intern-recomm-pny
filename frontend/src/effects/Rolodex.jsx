/**
 * Rolodex carousel: cards on a horizontal 3D wheel. Turn it with the buttons, the arrow keys, by dragging,
 * or by clicking above or below the front card. Only the front card can be read or focused.
 */
import { useRef, useState } from 'react'

import Icon from '../components/Icon.jsx'

import { useInView } from './useInView.js'
import { useMotion } from './useMotion.js'

const CARD = 250   // px, card height (matches h-[250px] below)

export default function Rolodex({ label, items, renderItem }) {
  const count = items.length
  const step = 360 / count
  const radius = Math.round(CARD / 2 / Math.tan(Math.PI / count)) + 14
  const [turn, setTurn] = useState(0)   // not wrapped, so the wheel always takes the short way round
  const [ref, seen] = useInView('-20% 0px')
  const { motion } = useMotion()
  const drag = useRef(null)
  const current = ((turn % count) + count) % count
  const shown = motion && !seen ? turn - 4 : turn   // spins into place the first time it is seen

  function onKeyDown(event) {
    const by = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[event.key]
    if (!by) return
    event.preventDefault()
    setTurn(turn + by)
  }
  // Mouse: drag up or down. Touch: swipe sideways, because up and down scrolls the page.
  const along = (event) => (event.pointerType === 'mouse' ? event.clientY : event.clientX)
  function onPointerUp(event) {
    if (drag.current === null) return
    const moved = along(event) - drag.current
    drag.current = null
    if (Math.abs(moved) < 6) {
      const box = event.currentTarget.getBoundingClientRect()
      const fromCentre = event.clientY - box.top - box.height / 2
      if (Math.abs(fromCentre) > CARD / 2) setTurn(turn + Math.sign(fromCentre))
    } else if (Math.abs(moved) > 30) setTurn(turn - Math.sign(moved) * Math.max(1, Math.round(Math.abs(moved) / 140)))
  }

  return (
    <div className="mx-auto max-w-3xl">
      <div ref={ref} tabIndex={0} role="group" aria-roledescription="carousel" aria-label={`${label}. Use the arrow keys to turn.`} onKeyDown={onKeyDown}
        onPointerDown={(e) => { drag.current = along(e) }} onPointerUp={onPointerUp} onPointerCancel={() => { drag.current = null }}
        className="rolodex h-[470px] cursor-grab touch-pan-y select-none rounded-xl focus-visible:outline-2 focus-visible:outline-indigo-600 active:cursor-grabbing">
        <div className="rolodex-wheel" style={{ transform: `translateZ(${-radius}px) rotateX(${shown * step}deg)` }}>
          {items.map((item, n) => {
            const front = n === current
            return (
              <div key={n} inert={!front} className="absolute inset-x-0 top-0 h-[250px] backface-hidden"
                style={{ transform: `rotateX(${-n * step}deg) translateZ(${radius}px)` }}>
                {renderItem(item)}
              </div>
            )
          })}
        </div>
      </div>
      <div className="mt-4 flex items-center justify-center gap-4">
        <button type="button" className="btn-secondary px-3" aria-label="Previous card" onClick={() => setTurn(turn - 1)}><Icon name="arrow" className="h-5 w-5 -rotate-90" /></button>
        <p aria-live="polite" className="min-w-16 text-center text-sm tabular-nums text-slate-600"><span className="sr-only">Card </span>{current + 1} of {count}</p>
        <button type="button" className="btn-secondary px-3" aria-label="Next card" onClick={() => setTurn(turn + 1)}><Icon name="arrow" className="h-5 w-5 rotate-90" /></button>
      </div>
    </div>
  )
}
