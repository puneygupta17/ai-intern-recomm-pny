/**
 * Pixel storm: square pixels whirl around, then settle into a picture. `text` settles into a word ("404");
 * without it they settle into a ranked list of bars (a pile of applicants becoming a shortlist).
 * Moving the pointer over the picture stirs it up again. Decorative: the page says the same in words.
 */
import { useEffect, useRef } from 'react'

import { useTheme } from '../hooks/useTheme.js'

import { clamp01, runCanvas, textPoints, themeColor } from './canvas2d.js'
import { useMotion } from './useMotion.js'

const CELL = 8          // px per pixel, including the gap
const STORM = 1.3       // seconds of storm before the pixels start to settle
const REACH = 90
const BARS = [0.92, 0.76, 0.6, 0.42, 0.26]   // sample shape only, not data

/** Five rows, longest first: a square "avatar", then a bar. */
function rankingPoints({ width, height }) {
  const points = []
  const rowHeight = Math.floor(height / BARS.length / CELL) * CELL   // whole cells, so the rows are evenly spaced
  const thick = Math.max(3, Math.floor((rowHeight * 0.5) / CELL))
  BARS.forEach((length, row) => {
    const top = row * rowHeight + CELL
    const columns = Math.floor((width * length) / CELL)
    for (let line = 0; line < thick; line += 1) {
      for (let column = 0; column < columns; column += 1) {
        if (column === thick) continue   // gap between avatar and bar
        points.push({ x: column * CELL, y: top + line * CELL, tone: column < thick ? 1 : row === 0 ? 0 : 2 })
      }
    }
  })
  return points
}

const makePixels = (points, { width, height }) => points.map((point) => ({
  ...point,
  tone: point.tone ?? (Math.random() < 0.12 ? 1 : 0),
  angle: Math.random() * Math.PI * 2,
  orbit: 0.15 + Math.random() * 0.4,
  speed: 1.2 + Math.random() * 2.2,
  delay: (point.y / height) * 0.6 + (point.x / width) * 0.4 + Math.random() * 0.4,
  stir: 0,
}))

export default function PixelStorm({ text = null, className = '' }) {
  const canvas = useRef(null)
  const { motion } = useMotion()
  const { theme } = useTheme()

  useEffect(() => {
    // Drawing needs ResizeObserver and a 2D canvas; tests have neither
    if (typeof ResizeObserver === 'undefined') return undefined
    const colors = [themeColor('bar'), themeColor('sky-500'), themeColor('pixel-soft')]
    let pixels = []
    return runCanvas(canvas.current, {
      layout(size) {
        pixels = makePixels(text ? textPoints(text, size, CELL) : rankingPoints(size), size)
      },
      draw(ctx, time, { width, height }, pointer) {
        pixels.forEach((pixel) => {
          const near = Math.hypot(pixel.x - pointer.x, pixel.y - pointer.y) < REACH
          pixel.stir += ((near ? 1 : 0) - pixel.stir) * (near ? 0.12 : 0.04)
          const settled = clamp01((time - STORM - pixel.delay) / 0.9)
          const storm = motion ? Math.max((1 - settled) ** 3, pixel.stir * 0.35) : 0
          const angle = pixel.angle + time * pixel.speed
          const stormX = width / 2 + Math.cos(angle) * width * pixel.orbit
          const stormY = height / 2 + Math.sin(angle) * height * pixel.orbit
          // Snapping to a half-cell grid keeps the blocky, pixelated movement
          const snap = (n) => Math.round(n / (CELL / 2)) * (CELL / 2)
          ctx.fillStyle = colors[pixel.tone]
          ctx.fillRect(snap(pixel.x + (stormX - pixel.x) * storm), snap(pixel.y + (stormY - pixel.y) * storm), CELL - 1.5, CELL - 1.5)
        })
      },
    })
  }, [motion, theme, text])

  return <canvas ref={canvas} aria-hidden="true" className={`block w-full ${className}`} />
}
