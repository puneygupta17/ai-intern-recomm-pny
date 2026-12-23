/**
 * 3D object trail: moving the mouse over the parent section leaves small tumbling 3D objects behind
 * (book, laptop, resume, badge). Pure CSS 3D; a fixed pool of boxes is reused, so nothing piles up.
 * Place it as the first child of a `relative` section; the content after it must be `relative` too.
 */
import { useEffect, useRef } from 'react'

import Icon from '../components/Icon.jsx'

import { useMotion } from './useMotion.js'

// [icon, width, height, depth, face colour, side colour]
const OBJECTS = [
  ['briefcase', 54, 42, 20, '#0071e3', '#00458a'],
  ['doc', 42, 54, 6, '#f5f5f7', '#b9d8f7'],
  ['spark', 42, 42, 42, '#0891b2', '#0e5a70'],
  ['bookmark', 40, 54, 14, '#5b5bd6', '#37378f'],
  ['target', 46, 46, 10, '#0a84ff', '#0058b0'],
  ['layers', 44, 44, 44, '#409cff', '#0066cc'],
]
const POOL = [...OBJECTS, ...OBJECTS, ...OBJECTS]
const SPACING = 95   // px of pointer travel between two objects

function Box({ shape: [icon, w, h, d, face, side] }) {
  const wall = (width, height, transform, color, child = null) => (
    <span className="absolute left-1/2 top-1/2 grid place-items-center rounded-[5px]"
      style={{ width, height, marginLeft: -width / 2, marginTop: -height / 2, transform, background: color }}>{child}</span>
  )
  const mark = <Icon name={icon} className={`h-6 w-6 ${icon === 'doc' ? 'text-[#0058b0]' : 'text-white'}`} />
  return (
    <>
      {wall(w, h, `translateZ(${d / 2}px)`, face, mark)}
      {wall(w, h, `rotateY(180deg) translateZ(${d / 2}px)`, face, mark)}
      {wall(d, h, `rotateY(90deg) translateZ(${w / 2}px)`, side)}
      {wall(d, h, `rotateY(-90deg) translateZ(${w / 2}px)`, side)}
      {wall(w, d, `rotateX(90deg) translateZ(${h / 2}px)`, side)}
      {wall(w, d, `rotateX(-90deg) translateZ(${h / 2}px)`, side)}
    </>
  )
}

export default function ObjectTrail() {
  const layer = useRef(null)
  const { motion } = useMotion()

  useEffect(() => {
    if (!motion) return undefined
    const boxes = [...layer.current.children]
    const section = layer.current.parentElement
    let last = null
    let next = 0

    function onMove(event) {
      if (event.pointerType !== 'mouse') return
      const area = section.getBoundingClientRect()
      const x = event.clientX - area.left
      const y = event.clientY - area.top
      last ??= { x, y }
      if (Math.hypot(x - last.x, y - last.y) < SPACING) return
      const drift = Math.max(-60, Math.min(60, (x - last.x) * 0.4))
      last = { x, y }
      const turn = (Math.random() < 0.5 ? -1 : 1) * (160 + Math.random() * 160)
      const at = (dx, dy, scale, angle) =>
        `translate(${x + dx}px, ${y + dy}px) perspective(700px) rotateX(${angle * 0.7}deg) rotateY(${angle}deg) scale(${scale})`
      const timing = { duration: 1500, easing: 'ease-out' }
      // Fade the wrapper, not the box: opacity on a preserve-3d element would flatten it
      boxes[next].animate([{ opacity: 0 }, { opacity: 1, offset: 0.15 }, { opacity: 1, offset: 0.6 }, { opacity: 0 }], timing)
      boxes[next].firstElementChild.animate([
        { transform: at(0, 0, 0.2, 20) },
        { transform: at(drift * 0.4, -26, 1, 20 + turn * 0.35), offset: 0.22, easing: 'ease-in' },
        { transform: at(drift, 130, 0.5, 20 + turn) },
      ], timing)
      next = (next + 1) % boxes.length
    }
    const onLeave = () => { last = null }
    section.addEventListener('pointermove', onMove)
    section.addEventListener('pointerleave', onLeave)
    return () => {
      section.removeEventListener('pointermove', onMove)
      section.removeEventListener('pointerleave', onLeave)
    }
  }, [motion])

  if (!motion) return null
  return (
    <div ref={layer} aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
      {POOL.map((shape, n) => (
        <div key={n} className="absolute left-0 top-0 opacity-0"><div className="h-0 w-0 transform-3d"><Box shape={shape} /></div></div>
      ))}
    </div>
  )
}
