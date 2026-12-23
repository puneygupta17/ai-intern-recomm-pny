/** Helpers shared by the two canvas effects (particle dispersion and pixel storm). */

/**
 * Runs `draw(ctx, time, size, pointer)` every frame while the canvas is on screen. `time` is in seconds and
 * restarts at 0 each time the canvas scrolls into view. `layout(size)` runs first and after every resize.
 * Returns a cleanup function.
 */
export function runCanvas(canvas, { layout, draw }) {
  const ctx = canvas.getContext('2d')
  const pointer = { x: -9999, y: -9999 }
  let size = null
  let frame = 0
  let start = null

  function resize() {
    const ratio = Math.min(window.devicePixelRatio || 1, 2)
    size = { width: canvas.clientWidth, height: canvas.clientHeight }
    canvas.width = size.width * ratio
    canvas.height = size.height * ratio
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0)
    if (size.width && size.height) layout(size)
  }
  function tick(now) {
    start ??= now
    ctx.clearRect(0, 0, size.width, size.height)
    if (size.width && size.height) draw(ctx, (now - start) / 1000, size, pointer)
    frame = requestAnimationFrame(tick)
  }
  function onMove(event) {
    const box = canvas.getBoundingClientRect()
    pointer.x = event.clientX - box.left
    pointer.y = event.clientY - box.top
  }
  function onLeave() {
    pointer.x = -9999
    pointer.y = -9999
  }

  resize()
  const resizer = new ResizeObserver(resize)
  resizer.observe(canvas)
  const watcher = new IntersectionObserver(([entry]) => {
    cancelAnimationFrame(frame)
    start = null
    if (entry.isIntersecting) frame = requestAnimationFrame(tick)
  }, { threshold: 0.15 })
  watcher.observe(canvas)
  canvas.addEventListener('pointermove', onMove)
  canvas.addEventListener('pointerleave', onLeave)

  return () => {
    cancelAnimationFrame(frame)
    resizer.disconnect()
    watcher.disconnect()
    canvas.removeEventListener('pointermove', onMove)
    canvas.removeEventListener('pointerleave', onLeave)
  }
}

/** Points (every `step` px) covered by `text` when it is centred in the given size. */
export function textPoints(text, { width, height }, step, maxFont = 260) {
  const canvas = document.createElement('canvas')
  canvas.width = Math.ceil(width)
  canvas.height = Math.ceil(height)
  const ctx = canvas.getContext('2d', { willReadFrequently: true })
  const font = (px) => `800 ${px}px ${getComputedStyle(document.body).fontFamily}`
  ctx.font = font(100)
  const fit = Math.min(maxFont, height * 0.7, (width * 0.86 * 100) / ctx.measureText(text).width)
  ctx.font = font(fit)
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillText(text, width / 2, height / 2)
  const { data } = ctx.getImageData(0, 0, canvas.width, canvas.height)
  const points = []
  for (let y = 0; y < canvas.height; y += step) {
    for (let x = 0; x < canvas.width; x += step) {
      if (data[(y * canvas.width + x) * 4 + 3] > 128) points.push({ x, y })
    }
  }
  return points
}

/** Theme colours by CSS variable name, e.g. themeColor('bar') → the value of --color-bar. */
export const themeColor = (name) => getComputedStyle(document.documentElement).getPropertyValue(`--color-${name}`).trim()

export const clamp01 = (n) => Math.min(1, Math.max(0, n))
export const easeOut = (n) => 1 - (1 - n) ** 3
