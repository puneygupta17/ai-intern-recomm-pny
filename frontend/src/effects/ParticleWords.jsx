/**
 * Particle dispersion: each word is drawn with dots, then blows away. The last word stays.
 * On the privacy page it shows what the ranking never sees. The words are also given as normal text.
 */
import { useEffect, useRef } from 'react'

import { useTheme } from '../hooks/useTheme.js'

import { clamp01, easeOut, runCanvas, textPoints, themeColor } from './canvas2d.js'
import { useMotion } from './useMotion.js'

const HOLD = 1.5      // seconds from a word's start until it begins to blow away
const WORD = 2.9      // seconds per word
const REACH = 70      // the pointer pushes dots within this distance (px)

function makeDots(text, size) {
  return textPoints(text, size, 4).map(({ x, y }) => ({
    x, y,
    push: { x: 0, y: 0 },
    from: { x: (Math.random() - 0.5) * 160, y: (Math.random() - 0.5) * 160 },
    wind: { x: 140 + Math.random() * 260, y: -30 - Math.random() * 150 },
    swirl: Math.random() * Math.PI * 2,
    delay: Math.random() * 0.25,
    radius: 1.1 + Math.random() * 0.9,
  }))
}

function drawDot(ctx, dot, t, stays, width, pointer) {
  const arrive = easeOut(clamp01((t - dot.delay) / 0.7))
  // The wind moves left to right, so dots on the left let go first
  const leave = stays ? 0 : clamp01((t - HOLD - (dot.x / width) * 0.5 - dot.delay * 0.6) / 0.8)
  const alpha = arrive * (1 - leave)
  if (alpha <= 0.01) return
  const dx = dot.x - pointer.x
  const dy = dot.y - pointer.y
  const distance = Math.hypot(dx, dy) || 1
  const force = distance < REACH ? (1 - distance / REACH) * 45 : 0
  dot.push.x += ((dx / distance) * force - dot.push.x) * 0.12
  dot.push.y += ((dy / distance) * force - dot.push.y) * 0.12
  const x = dot.x + dot.from.x * (1 - arrive) + dot.wind.x * leave * leave + Math.sin(dot.swirl + leave * 6) * 24 * leave + dot.push.x
  const y = dot.y + dot.from.y * (1 - arrive) + dot.wind.y * leave * leave + Math.cos(dot.swirl + leave * 5) * 24 * leave + dot.push.y
  ctx.globalAlpha = alpha
  ctx.beginPath()
  ctx.arc(x, y, dot.radius * (1 - leave * 0.5), 0, Math.PI * 2)
  ctx.fill()
}

export default function ParticleWords({ words, last, className = 'h-56 sm:h-72' }) {
  const canvas = useRef(null)
  const { motion } = useMotion()
  const { theme } = useTheme()
  const list = words.join('|')

  useEffect(() => {
    if (!motion) return undefined
    const all = [...list.split('|'), last]
    let sets = []
    const colors = { gone: themeColor('slate-500'), kept: themeColor('bar') }
    return runCanvas(canvas.current, {
      layout: (size) => { sets = all.map((word) => makeDots(word, size)) },
      draw(ctx, time, size, pointer) {
        const n = Math.min(Math.floor(time / WORD), all.length - 1)
        const stays = n === all.length - 1
        ctx.fillStyle = stays ? colors.kept : colors.gone
        sets[n].forEach((dot) => drawDot(ctx, dot, time - n * WORD, stays, size.width, pointer))
        ctx.globalAlpha = 1
      },
    })
  }, [motion, theme, list, last])

  return (
    <div>
      <p className={motion ? 'sr-only' : 'flex flex-wrap justify-center gap-x-6 gap-y-2 max-lg:pt-8 text-3xl font-semibold sm:text-5xl'}>
        {words.map((word) => <span key={word}><s className="text-slate-500">{word}</s> </span>)}
        <span className="text-indigo-700">{last}</span>
      </p>
      {motion && <canvas ref={canvas} aria-hidden="true" className={`block w-full ${className}`} />}
    </div>
  )
}
