import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach } from 'vitest'

// jsdom has no scrolling; the public shell calls this after a link is followed.
window.scrollTo = () => {}

afterEach(() => {
  cleanup()
  localStorage.clear()
})
