/** Dark mode: the toggle switches the page theme, remembers it, and theme-init.js restores it before the first paint. */
import { readFileSync } from 'node:fs'

import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import ThemeToggle from '../components/ThemeToggle.jsx'
import { THEME_KEY } from '../hooks/useTheme.js'

const root = document.documentElement
const initScript = readFileSync('public/theme-init.js', 'utf8')

function runInit({ deviceIsDark }) {
  vi.stubGlobal('matchMedia', () => ({ matches: deviceIsDark }))
  new Function(initScript)()
}

beforeEach(() => { delete root.dataset.theme })
afterEach(() => vi.unstubAllGlobals())

describe('ThemeToggle', () => {
  it('switches to dark and back, and saves the choice', () => {
    render(<ThemeToggle />)
    fireEvent.click(screen.getByRole('button', { name: 'Switch to dark mode' }))
    expect(root.dataset.theme).toBe('dark')
    expect(localStorage.getItem(THEME_KEY)).toBe('dark')
    fireEvent.click(screen.getByRole('button', { name: 'Switch to light mode' }))
    expect(root.dataset.theme).toBe('light')
    expect(localStorage.getItem(THEME_KEY)).toBe('light')
  })

  it('keeps two toggles on one page in step', () => {
    render(<><ThemeToggle /><ThemeToggle showText /></>)
    fireEvent.click(screen.getAllByRole('button')[0])
    expect(screen.getAllByRole('button', { name: 'Switch to light mode' })).toHaveLength(2)
  })
})

describe('theme-init.js', () => {
  it('follows the device setting when nothing is saved', () => {
    runInit({ deviceIsDark: true })
    expect(root.dataset.theme).toBe('dark')
    runInit({ deviceIsDark: false })
    expect(root.dataset.theme).toBe('light')
  })

  it('prefers the saved choice over the device setting', () => {
    localStorage.setItem(THEME_KEY, 'light')
    runInit({ deviceIsDark: true })
    expect(root.dataset.theme).toBe('light')
  })
})
