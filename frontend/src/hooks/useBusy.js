/**
 * One busy flag per item, so that finishing the request of one card does not re-enable another.
 * A second request for a busy item is ignored. Returns [busyIds, run(id, action)].
 */
import { useCallback, useRef, useState } from 'react'

export function useBusy() {
  const running = useRef(new Set())
  const [busy, setBusy] = useState(() => new Set())

  const run = useCallback(async (id, action) => {
    if (running.current.has(id)) return
    running.current.add(id)
    setBusy(new Set(running.current))
    try {
      await action()
    } finally {
      running.current.delete(id)
      setBusy(new Set(running.current))
    }
  }, [])

  return [busy, run]
}
