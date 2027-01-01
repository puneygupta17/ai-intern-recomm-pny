/**
 * Run one request at a time: a second click while the first is still running is ignored.
 * Returns [busy, run]. `busy` is for disabling buttons; the ref is what stops a double click, because it
 * changes at once, before React renders again.
 */
import { useCallback, useRef, useState } from 'react'

export function useSingleFlight() {
  const running = useRef(false)
  const [busy, setBusy] = useState(false)
  const run = useCallback(async (action) => {
    if (running.current) return
    running.current = true
    setBusy(true)
    try {
      await action()
    } finally {
      running.current = false
      setBusy(false)
    }
  }, [])
  return [busy, run]
}
