/**
 * Rolodex carousel: cards on a horizontal 3D wheel. Turn it with the buttons, the arrow keys, by dragging,
 * or by clicking above or below the front card. Only the front card can be read or focused.
 *
 * Each card is placed on its own (there is no shared preserve-3d space), and cards round the back are
 * hidden, so the browser never has to sort overlapping 3D layers; that sorting is what makes such wheels flicker.
 */
import { useLayoutEffect, useRef, useState } from 'react'

import Icon from '../components/Icon.jsx'

import { useInView } from './useInView.js'
import { useMotion } from './useMotion.js'

const CARD = 250   // px, card height (matches h-[250px] below)

/** Moves the cards. Positions are counted in cards: 0 has the first card in front, 1.5 is between two cards. */
function createWheel(cards, start) {
  const count = cards.length
  const step = 360 / count
  const radius = Math.round(CARD / 2 / Math.tan(Math.PI / count)) + 14
  let position = start
  let frame = 0

  function place(next) {
    position = next
    cards.forEach((card, n) => {
      const away = ((((n - position + count / 2) % count) + count) % count) - count / 2   // cards from the front, shortest way
      const hidden = Math.abs(away) > 2
      card.style.visibility = hidden ? 'hidden' : 'visible'
      if (hidden) return
      card.style.zIndex = String(10 - Math.round(Math.abs(away) * 2))
      card.style.transform = `translateZ(${-radius}px) rotateX(${-away * step}deg) translateZ(${radius}px)`
    })
  }
  const stop = () => cancelAnimationFrame(frame)
  /** Glides to a position from wherever the wheel is now, also in the middle of another turn. */
  function glide(target) {
    stop()
    let last = performance.now()
    function tick(now) {
      const seconds = Math.min(0.05, Math.max(0, (now - last) / 1000))
      last = now
      const left = (target - position) * Math.exp(-7 * seconds)
      if (Math.abs(left) < 0.001) {
        place(target)
        return
      }
      place(target - left)
      frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
  }
  function jump(target) {
    stop()
    place(target)
  }
  place(start)
  return { glide, jump, stop, position: () => position }
}

export default function Rolodex({ label, items, renderItem }) {
  const count = items.length
  const [turn, setTurn] = useState(0)   // not wrapped, so the wheel always takes the short way round
  const [root, seen] = useInView('-20% 0px')
  const { motion } = useMotion()
  const wheel = useRef(null)
  const drag = useRef(null)
  const current = ((turn % count) + count) % count

  useLayoutEffect(() => {
    wheel.current = createWheel([...root.current.children], 0)
    return () => wheel.current.stop()
  }, [root, count])

  useLayoutEffect(() => {
    if (!motion) wheel.current.jump(turn)
    else if (!seen) wheel.current.jump(turn - 4)   // spins into place the first time it is seen
    else wheel.current.glide(turn)
  }, [turn, seen, motion])

  function onKeyDown(event) {
    const by = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[event.key]
    if (!by) return
    event.preventDefault()
    setTurn((t) => t + by)
  }

  // Mouse: drag up or down. Touch: swipe sideways, because up and down scrolls the page.
  const along = (event) => (event.pointerType === 'mouse' ? event.clientY : event.clientX)
  function onPointerDown(event) {
    if (event.button === 0) drag.current = { from: along(event), start: wheel.current.position(), moving: false }
  }
  function onPointerMove(event) {
    if (!drag.current) return
    if (!event.buttons) {   // released where we could not see it
      drag.current = null
      return
    }
    const moved = along(event) - drag.current.from
    if (!drag.current.moving && Math.abs(moved) < 6) return
    if (!drag.current.moving) {
      drag.current.moving = true
      event.currentTarget.setPointerCapture(event.pointerId)   // keeps the drag alive outside the wheel
    }
    wheel.current.jump(drag.current.start - moved / CARD)
  }
  function onPointerUp(event) {
    if (!drag.current) return
    const { from, moving } = drag.current
    if (moving) {
      settle(along(event) - from)
      return
    }
    drag.current = null
    const box = event.currentTarget.getBoundingClientRect()
    const fromCentre = event.clientY - box.top - box.height / 2
    if (Math.abs(fromCentre) > CARD / 2) setTurn((t) => t + Math.sign(fromCentre))
  }
  /** Ends a drag on the nearest card; a short flick still turns one card. */
  function settle(moved = 0) {
    if (!drag.current) return
    const { start, moving } = drag.current
    drag.current = null
    if (!moving) return
    let next = Math.round(wheel.current.position())
    if (next === Math.round(start) && Math.abs(moved) > 30) next -= Math.sign(moved)
    if (next !== turn) setTurn(next)
    else if (motion) wheel.current.glide(next)
    else wheel.current.jump(next)
  }

  return (
    <div className="mx-auto max-w-3xl">
      <div ref={root} tabIndex={0} role="group" aria-roledescription="carousel" aria-label={`${label}. Use the arrow keys to turn.`} onKeyDown={onKeyDown}
        onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={onPointerUp} onPointerCancel={() => settle()}
        className="rolodex h-[470px] cursor-grab touch-pan-y select-none rounded-xl focus-visible:outline-2 focus-visible:outline-indigo-600 active:cursor-grabbing">
        {items.map((item, n) => (
          <div key={n} inert={n !== current} className="absolute inset-x-4 top-[110px] h-[250px]">{renderItem(item)}</div>
        ))}
      </div>
      <div className="mt-4 flex items-center justify-center gap-4">
        <button type="button" className="btn-secondary px-3" aria-label="Previous card" onClick={() => setTurn((t) => t - 1)}><Icon name="arrow" className="h-5 w-5 -rotate-90" /></button>
        <p aria-live="polite" className="min-w-16 text-center text-sm tabular-nums text-slate-600"><span className="sr-only">Card </span>{current + 1} of {count}</p>
        <button type="button" className="btn-secondary px-3" aria-label="Next card" onClick={() => setTurn((t) => t + 1)}><Icon name="arrow" className="h-5 w-5 rotate-90" /></button>
      </div>
    </div>
  )
}
