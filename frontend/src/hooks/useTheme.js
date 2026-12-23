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

function applyTheme(next) {
  document.documentElement.dataset.theme = next
  listeners.forEach((listener) => listener())
}

function toggleTheme() {
  const next = currentTheme() === 'dark' ? 'light' : 'dark'
  try {
    localStorage.setItem(THEME_KEY, next)
  } catch { /* storage blocked: the choice lasts until the page is reloaded */ }
  // Cross-fade the whole page where the browser can (index.css turns it off for reduced motion)
  if (document.startViewTransition) document.startViewTransition(() => applyTheme(next))
  else applyTheme(next)
}

export function useTheme() {
  return { theme: useSyncExternalStore(subscribe, currentTheme), toggleTheme }
}
