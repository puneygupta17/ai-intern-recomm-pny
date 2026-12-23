/**
 * Generates public/media/hero-loop.mp4 (and its .jpg poster), the clip behind the video text mask.
 * A one-off tool, not part of the build. It draws each frame on a canvas and encodes it with WebCodecs in
 * the installed Google Chrome. Every movement repeats after LENGTH seconds, so the loop has no visible seam.
 *
 *   npm i --no-save playwright-core@1 mediabunny@1 && node scripts/make-hero-video.mjs
 */
import { readFileSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { dirname, join } from 'node:path'

const require = createRequire(join(process.cwd(), 'package.json'))
const { chromium } = require('playwright-core')
const muxer = readFileSync(join(dirname(require.resolve('mediabunny')), 'mediabunny.min.mjs'), 'utf8')

const browser = await chromium.launch({ channel: 'chrome' })
const page = await browser.newPage()
// WebCodecs needs a secure origin, and http://localhost counts as one; nothing is really served there
await page.route('http://localhost/**', (route) => (route.request().url().endsWith('.mjs')
  ? route.fulfill({ contentType: 'text/javascript', body: muxer })
  : route.fulfill({ contentType: 'text/html', body: '<!doctype html>' })))
await page.goto('http://localhost/')

const result = await page.evaluate(async () => {
  const { Output, Mp4OutputFormat, BufferTarget, CanvasSource } = await import('/mediabunny.mjs')
  const [WIDTH, HEIGHT, FPS, LENGTH] = [1200, 400, 24, 8]
  const canvas = Object.assign(document.createElement('canvas'), { width: WIDTH, height: HEIGHT })
  const ctx = canvas.getContext('2d')
  const TAU = Math.PI * 2
  // Mid-tone colours only: they must be readable on both a white and a near-black page
  const blobs = [['#0891b2', 0.1, 0.3], ['#6d4be0', 0.45, 0.8], ['#0a84ff', 0.8, 0.2], ['#c0399f', 0.98, 0.75], ['#0e8f8a', 0.3, 1]]
  const rows = [[60, 1, '#ffffff55'], [170, -1, '#00184433'], [280, 1, '#ffffff44'], [385, -1, '#00184433']]

  function draw(phase) {   // phase runs from 0 to 1
    ctx.fillStyle = '#0071e3'
    ctx.fillRect(0, 0, WIDTH, HEIGHT)
    blobs.forEach(([color, x, y], n) => {
      const cx = (x + 0.12 * Math.sin(TAU * phase + n * 1.7)) * WIDTH
      const cy = (y + 0.35 * Math.cos(TAU * phase + n * 2.3)) * HEIGHT
      const glow = ctx.createRadialGradient(cx, cy, 0, cx, cy, 330)
      glow.addColorStop(0, color)
      glow.addColorStop(1, `${color}00`)
      ctx.fillStyle = glow
      ctx.fillRect(0, 0, WIDTH, HEIGHT)
    })
    // Rows of internship cards streaming past in both directions; each moves exactly one card per loop
    rows.forEach(([y, direction, color]) => {
      for (let n = -1; n < 7; n += 1) {
        const x = (n + direction * phase) * 230
        ctx.fillStyle = color
        ctx.beginPath()
        ctx.roundRect(x, y - 42, 200, 84, 14)
        ctx.fill()
        ctx.fillRect(x + 16, y - 24, 32, 32)
        ctx.fillRect(x + 60, y - 22, 110, 10)
        ctx.fillRect(x + 60, y - 4, 70, 10)
        ctx.fillRect(x + 16, y + 20, 160, 8)
      }
    })
  }

  const output = new Output({ format: new Mp4OutputFormat({ fastStart: 'in-memory' }), target: new BufferTarget() })
  const source = new CanvasSource(canvas, { codec: 'avc', bitrate: 1_100_000 })
  output.addVideoTrack(source, { frameRate: FPS })
  await output.start()
  for (let n = 0; n < FPS * LENGTH; n += 1) {
    draw(n / (FPS * LENGTH))
    await source.add(n / FPS, 1 / FPS)
  }
  await output.finalize()
  draw(0)
  const base64 = (bytes) => btoa(Array.from(new Uint8Array(bytes), (b) => String.fromCharCode(b)).join(''))
  return { video: base64(output.target.buffer), poster: canvas.toDataURL('image/jpeg', 0.8).split(',')[1] }
})
await browser.close()
for (const [name, data] of [['hero-loop.mp4', result.video], ['hero-loop.jpg', result.poster]]) {
  const bytes = Buffer.from(data, 'base64')
  writeFileSync(new URL(`../public/media/${name}`, import.meta.url), bytes)
  console.log(name, `${Math.round(bytes.length / 1024)} KB`)
}
