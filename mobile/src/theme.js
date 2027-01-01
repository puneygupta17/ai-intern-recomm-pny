/**
 * The design tokens, light and dark. The phone's setting decides which is used.
 *
 * - Type: four sizes and no others. Weight and colour do the rest of the work.
 * - Grid: every space and size is a multiple of 8; 4 is the half step, for text lines and things that belong together.
 * - Depth: page → `glass` (cards) → `inner` (fields and buttons on a card) → `bar` (floats, with blur).
 *
 * `__tests__/design.test.js` checks these rules, and that text stays readable on glass.
 */
import { useColorScheme } from 'react-native'

export const TYPE = {
  title: { fontSize: 32, lineHeight: 40 },
  heading: { fontSize: 20, lineHeight: 24 },
  body: { fontSize: 16, lineHeight: 24 },
  small: { fontSize: 14, lineHeight: 20 },
}

export const light = {
  page: '#eef2f9', surface: '#ffffff', border: '#c9ced8', line: 'rgba(29,29,31,0.10)', text: '#1d1d1f', muted: '#55565c',
  accent: '#0071e3', link: '#005bb8', tint: '#dcebfb', onTint: '#00458a', track: 'rgba(29,29,31,0.10)',
  danger: '#b91c1c', dangerTint: '#fdeaea', onDanger: '#991b1b',
  successTint: '#dff5e6', onSuccess: '#166534', warningTint: '#fdf1cf', onWarning: '#78350f',
  sky: '#e0f2fe', onSky: '#075985', violet: '#ede9fe', onViolet: '#5b21b6',
  score: { skill: '#0071e3', semantic: '#0ea5e9', preference: '#f59e0b', collaborative: '#10b981' },
  glass: 'rgba(255,255,255,0.64)', inner: 'rgba(255,255,255,0.72)', bar: 'rgba(255,255,255,0.64)', edge: 'rgba(255,255,255,0.96)',
  shadow: '0px 8px 24px rgba(24,54,104,0.10)', scrim: 'rgba(16,24,40,0.40)',
}
export const dark = {
  page: '#070a10', surface: '#141a24', border: '#46546b', line: 'rgba(255,255,255,0.10)', text: '#f4f7fb', muted: '#b4bfd1',
  accent: '#0071e3', link: '#7dbcff', tint: '#123255', onTint: '#bddeff', track: 'rgba(255,255,255,0.14)',
  danger: '#b91c1c', dangerTint: '#3d1d1f', onDanger: '#ffb0ab',
  successTint: '#123a25', onSuccess: '#86efac', warningTint: '#3b2d11', onWarning: '#fbd98a',
  sky: '#14364d', onSky: '#8bd3fb', violet: '#32264f', onViolet: '#cbb8ff',
  score: { skill: '#3d9bff', semantic: '#22d3ee', preference: '#f59e0b', collaborative: '#10b981' },
  glass: 'rgba(160,190,235,0.10)', inner: 'rgba(160,190,235,0.10)', bar: 'rgba(14,20,31,0.72)', edge: 'rgba(255,255,255,0.14)',
  shadow: '0px 8px 24px rgba(0,0,0,0.32)', scrim: 'rgba(0,0,0,0.64)',
}
/** Heading band of the best match, as on the website's example card. White text passes 4.5:1 on all of it. */
export const BAND = ['#00458a', '#0066cc', '#0071e3']

export function useTheme() {
  const isDark = useColorScheme() === 'dark'
  return { isDark, c: isDark ? dark : light }
}
