/**
 * Light or dark theme. The current value lives in <html data-theme> (set first by public/theme-init.js);
 * index.css swaps the palette from it. The visitor's choice is kept in localStorage.
 */
import { useSyncExternalStore } from 'react'

export const THEME_KEY = 'irs.theme'
const listeners = new Set()

function subscribe(listener) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

const currentTheme = () => (document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light')

function toggleTheme() {
  const next = currentTheme() === 'dark' ? 'light' : 'dark'
  document.documentElement.dataset.theme = next
  try {
    localStorage.setItem(THEME_KEY, next)
  } catch { /* storage blocked: the choice lasts until the page is reloaded */ }
  listeners.forEach((listener) => listener())
}

export function useTheme() {
  return { theme: useSyncExternalStore(subscribe, currentTheme), toggleTheme }
}
