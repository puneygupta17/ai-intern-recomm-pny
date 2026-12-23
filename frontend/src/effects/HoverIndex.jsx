/**
 * Hover index: a large numbered list. With a mouse, the hovered row stands out and its picture follows the
 * pointer. All text is always visible, so touch and keyboard users miss only the decoration.
 */
import { useEffect, useRef, useState } from 'react'

import { useMotion } from './useMotion.js'

export default function HoverIndex({ items }) {
  const [active, setActive] = useState(null)
  const root = useRef(null)
  const float = useRef(null)
  const { motion } = useMotion()

  useEffect(() => {
    if (!motion) return undefined
    const area = root.current
    let frame = 0
    let target = null
    let at = null

    function tick() {
      at.x += (target.x - at.x) * 0.14
      at.y += (target.y - at.y) * 0.14
      const tilt = Math.max(-12, Math.min(12, (target.x - at.x) * 0.08))
      float.current.style.transform = `translate(${at.x}px, ${at.y}px) translate(-50%, -50%) rotate(${tilt}deg)`
      frame = Math.hypot(target.x - at.x, target.y - at.y) > 0.3 ? requestAnimationFrame(tick) : 0
    }
    function onMove(event) {
      if (event.pointerType !== 'mouse') return
      const box = area.getBoundingClientRect()
      // Kept in the right half, so the picture does not cover the row's title
      target = { x: Math.max(box.width * 0.72, Math.min(box.width - 150, event.clientX - box.left)), y: event.clientY - box.top }
      at ??= { ...target }
      frame ||= requestAnimationFrame(tick)
    }
    area.addEventListener('pointermove', onMove)
    return () => {
      cancelAnimationFrame(frame)
      area.removeEventListener('pointermove', onMove)
    }
  }, [motion])

  return (
    <div ref={root} className="relative" onPointerLeave={() => setActive(null)}>
      <ul className="border-t border-slate-300">
        {items.map(({ title, text }, n) => (
          <li key={title} onPointerEnter={(e) => { if (e.pointerType === 'mouse') setActive(n) }}
            className={`grid gap-x-8 gap-y-1 border-b border-slate-300 py-6 transition duration-300 sm:py-8 sm:grid-cols-[4rem_1fr] sm:items-baseline lg:pr-[40%] ${
              active !== null && active !== n ? 'opacity-45' : ''}`}>
            <span aria-hidden="true" className="text-sm tabular-nums text-slate-500">{String(n + 1).padStart(2, '0')}</span>
            <h3 className={`text-3xl font-semibold transition duration-300 sm:text-4xl ${active === n ? 'translate-x-3 text-indigo-700' : 'text-slate-900'}`}>{title}</h3>
            <p className="max-w-lg sm:col-start-2 leading-relaxed text-slate-600">{text}</p>
          </li>
        ))}
      </ul>
      {motion && (
        <div ref={float} aria-hidden="true" className="pointer-events-none absolute left-0 top-0 z-10 hidden w-72 lg:block">
          {items.map(({ title, art }, n) => (
            <div key={title} className={`absolute inset-x-0 top-0 -translate-y-1/2 transition duration-300 ${active === n ? 'scale-100 opacity-100' : 'scale-75 opacity-0'}`}>{art}</div>
          ))}
        </div>
      )}
    </div>
  )
}
