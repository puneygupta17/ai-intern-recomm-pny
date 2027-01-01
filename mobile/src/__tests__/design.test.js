/** The design rules of theme.js, checked on the source of every screen: four text sizes, the 8-point grid, readable glass. */
import fs from 'fs'
import path from 'path'

import { BAND, dark, light, TYPE } from '../theme'

const SRC = path.join(__dirname, '..')
const files = fs.readdirSync(SRC, { recursive: true }).filter((f) => f.endsWith('.js') && !f.includes('__tests__'))
const read = (f) => fs.readFileSync(path.join(SRC, f), 'utf8')

test('there are four text sizes, and no screen sets its own', () => {
  expect(Object.keys(TYPE)).toHaveLength(4)
  const own = files.filter((f) => f !== 'theme.js' && /fontSize: *\d|lineHeight: *\d/.test(read(f)))
  expect(own).toEqual([])
})

test('spaces and sizes are on the 8-point grid (4 is the half step)', () => {
  const sizes = /\b((?:padding|margin)\w*|gap|rowGap|columnGap|(?:min|max)?(?:height|width|Height|Width)|border\w*Radius): *(-?\d+(?:\.\d+)?)/g
  const found = files.flatMap((f) => [...read(f).matchAll(sizes)].map((m) => ({ f, rule: m[0], value: Number(m[2]) })))
  expect(found.length).toBeGreaterThan(50) // the pattern still matches the code
  expect(found.filter(({ value }) => value % 4 !== 0)).toEqual([])
  expect(Object.values(TYPE).filter((t) => t.lineHeight % 4 !== 0)).toEqual([])
})

/** [r, g, b, alpha] of '#rrggbb' or 'rgba(r,g,b,a)'. */
function parse(colour) {
  if (colour[0] === '#') return [...[1, 3, 5].map((n) => parseInt(colour.slice(n, n + 2), 16)), 1]
  return colour.match(/[\d.]+/g).map(Number)
}
/** The colour seen when `top` lies on the solid colour `below`. */
function over(top, below) {
  const [r, g, b, a] = parse(top)
  const under = parse(below)
  return `#${[r, g, b].map((v, n) => Math.round(v * a + under[n] * (1 - a)).toString(16).padStart(2, '0')).join('')}`
}
function luminance(colour) {
  const [r, g, b] = parse(colour).map((v) => v / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}
function contrast(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}

describe.each([['light', light], ['dark', dark]])('%s colours', (_name, c) => {
  const card = over(c.glass, c.page)
  const grounds = [c.page, card, over(c.inner, card), c.surface]

  test.each(['text', 'muted', 'link', 'onSuccess', 'onWarning'])('%s reaches 4.5:1 on the page, on glass and on a field', (name) => {
    expect(Math.min(...grounds.map((g) => contrast(c[name], g)))).toBeGreaterThanOrEqual(4.5)
  })

  test('tinted boxes and filled buttons reach 4.5:1', () => {
    const pairs = [[c.onTint, c.tint], [c.onDanger, c.dangerTint], [c.onSuccess, c.successTint], [c.onWarning, c.warningTint], [c.onSky, c.sky], [c.onViolet, c.violet], ...BAND.map((b) => ['#ffffff', b]), ['#ffffff', c.accent], ['#ffffff', c.danger]]
    expect(Math.min(...pairs.map(([a, b]) => contrast(a, b)))).toBeGreaterThanOrEqual(4.5)
  })
})
