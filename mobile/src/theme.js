/** Colours of the website (frontend/src/index.css), light and dark. The phone's setting decides which is used. */
import { useColorScheme } from 'react-native'

const light = {
  page: '#f5f5f7', surface: '#ffffff', border: '#d2d2d7', line: '#e3e3e8', text: '#1d1d1f', muted: '#5f5f64',
  accent: '#0071e3', link: '#0066cc', tint: '#edf5fd', onTint: '#00458a', track: '#e3e3e8',
  danger: '#b91c1c', dangerTint: '#fef2f2', onDanger: '#991b1b',
  successTint: '#f0fdf4', onSuccess: '#166534', warningTint: '#fffbeb', onWarning: '#78350f',
}
const dark = {
  page: '#080b11', surface: '#141a24', border: '#3a475c', line: '#273142', text: '#f4f7fb', muted: '#aeb9cc',
  accent: '#0071e3', link: '#6cb4ff', tint: '#112a47', onTint: '#bddeff', track: '#273142',
  danger: '#b91c1c', dangerTint: '#351a1b', onDanger: '#ffa8a3',
  successTint: '#10301f', onSuccess: '#86efac', warningTint: '#33270f', onWarning: '#fbd98a',
}
export const SCORE_COLOURS = { skill: '#0a84ff', semantic: '#0ea5e9', preference: '#f59e0b', collaborative: '#10b981' }

export function useTheme() {
  const isDark = useColorScheme() === 'dark'
  return { isDark, c: isDark ? dark : light }
}
