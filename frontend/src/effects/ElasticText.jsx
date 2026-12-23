/**
 * Elastic text: letters stretch towards the pointer and spring back. Tapping, or the text first scrolling
 * into view, sends one wave through it. Screen readers get the plain sentence.
 */
import { useEffect, useRef } from 'react'

import { useMotion } from './useMotion.js'

const REACH = 130        // px
const STIFFNESS = 0.14
const DAMPING = 0.8

export default function ElasticText({ children: text }) {
  const root = useRef(null)
  const { motion } = useMotion()

  useEffect(() => {
    if (!motion) return undefined
    const element = root.current
    const area = element.parentElement
    const letters = [...element.querySelectorAll('[data-letter]')].map((node) => ({ node, stretch: 0, speed: 0 }))
    let pointer = null
    let frame = 0
    const timers = []

    function tick() {
      let moving = false
      const box = element.getBoundingClientRect()
      letters.forEach((letter) => {
        // offsetLeft/Top ignore the transform, so stretching a letter does not move its own target
        const x = box.left + letter.node.offsetLeft + letter.node.offsetWidth / 2
        const y = box.top + letter.node.offsetTop + letter.node.offsetHeight / 2
        const distance = pointer ? Math.hypot(pointer.x - x, pointer.y - y) : Infinity
        const target = distance < REACH ? (1 - distance / REACH) ** 1.5 : 0
        letter.speed = (letter.speed + (target - letter.stretch) * STIFFNESS) * DAMPING
        letter.stretch += letter.speed
        if (Math.abs(letter.speed) > 0.001 || Math.abs(target - letter.stretch) > 0.001) moving = true
        letter.node.style.transform = `scale(${1 - letter.stretch * 0.12}, ${1 + letter.stretch * 0.55})`
      })
      frame = moving ? requestAnimationFrame(tick) : 0
    }
    const wake = () => { frame ||= requestAnimationFrame(tick) }
    function wave() {
      letters.forEach((letter, n) => timers.push(setTimeout(() => { letter.speed += 0.28; wake() }, n * 22)))
    }
    function onMove(event) {
      if (event.pointerType !== 'mouse') return
      pointer = { x: event.clientX, y: event.clientY }
      wake()
    }
    function onLeave() {
      pointer = null
      wake()
    }

    const watcher = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) return
      wave()
      watcher.disconnect()
    }, { threshold: 0.8 })
    watcher.observe(element)
    area.addEventListener('pointermove', onMove)
    area.addEventListener('pointerleave', onLeave)
    area.addEventListener('pointerdown', wave)
    return () => {
      cancelAnimationFrame(frame)
      timers.forEach(clearTimeout)
      watcher.disconnect()
      area.removeEventListener('pointermove', onMove)
      area.removeEventListener('pointerleave', onLeave)
      area.removeEventListener('pointerdown', wave)
      letters.forEach(({ node }) => { node.style.transform = '' })
    }
  }, [motion, text])

  if (!motion) return text
  return (
    <>
      <span className="sr-only">{text}</span>
      <span ref={root} aria-hidden="true" className="relative block cursor-default select-none">
        {text.split(' ').map((word, w) => (
          <span key={w}>
            <span className="whitespace-nowrap">
              {[...word].map((letter, n) => <span key={n} data-letter className="inline-block origin-bottom will-change-transform">{letter}</span>)}
            </span>{' '}
          </span>
        ))}
      </span>
    </>
  )
}
