/**
 * Are the decorative effects allowed to move? Only if the device does not ask for reduced motion and the
 * visitor has not paused them (<html data-motion="off">, restored by public/theme-init.js).
 * Every effect has a still version that carries the same content.
 */
import { useSyncExternalStore } from 'react'

export const MOTION_KEY = 'irs.motion'
const QUERY = '(prefers-reduced-motion: no-preference)'
const listeners = new Set()

// No matchMedia (tests, very old browsers) counts as "no motion"
const deviceAllows = () => Boolean(window.matchMedia?.(QUERY).matches)
const isPaused = () => document.documentElement.dataset.motion === 'off'
const canMove = () => deviceAllows() && !isPaused()

function subscribe(listener) {
  const media = window.matchMedia?.(QUERY)
  media?.addEventListener?.('change', listener)
  listeners.add(listener)
  return () => {
    media?.removeEventListener?.('change', listener)
    listeners.delete(listener)
  }
}

function toggleMotion() {
  const next = isPaused() ? 'on' : 'off'
  document.documentElement.dataset.motion = next
  try {
    localStorage.setItem(MOTION_KEY, next)
  } catch { /* storage blocked: the choice lasts until the page is reloaded */ }
  listeners.forEach((listener) => listener())
}

export function useMotion() {
  const motion = useSyncExternalStore(subscribe, canMove)
  const allowed = useSyncExternalStore(subscribe, deviceAllows)
  return { motion, allowed, toggleMotion }
}
