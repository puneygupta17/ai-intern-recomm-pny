/**
 * Load server data for a component: { data, error, loading, reload, setData } (design §9.7).
 *
 * `load(signal)` runs again whenever a value in `deps` changes, or when `reload()` is called. Each run
 * gets its own AbortSignal and the previous run is aborted, so a slow old response can never overwrite a
 * newer one. `loading` is derived (the last finished run is not the current one) rather than set inside
 * the effect; the previous data stays visible while a reload is in flight.
 *
 * `setData()` during a load runs that load again: its answer may be older than the change just made.
 */
import { useCallback, useEffect, useRef, useState } from 'react'

export function useApi(load, deps) {
  const [version, setVersion] = useState(0)
  const [result, setResult] = useState({ key: null, data: null, error: null })
  const loadRef = useRef(load)
  const inFlight = useRef(false)
  useEffect(() => {
    loadRef.current = load // always call the latest closure, without making `load` a dependency
  })

  const key = `${JSON.stringify(deps)}#${version}`
  useEffect(() => {
    const controller = new AbortController()
    inFlight.current = true
    loadRef.current(controller.signal).then(
      (data) => {
        if (controller.signal.aborted) return
        inFlight.current = false
        setResult({ key, data, error: null })
      },
      (error) => {
        if (controller.signal.aborted) return
        inFlight.current = false
        setResult((r) => ({ key, data: r.data, error }))
      },
    )
    return () => controller.abort()
  }, [key])

  const reload = useCallback(() => setVersion((v) => v + 1), [])
  const setData = useCallback(
    (update) => {
      setResult((r) => ({ ...r, data: typeof update === 'function' ? update(r.data) : update }))
      if (inFlight.current) reload()
    },
    [reload],
  )
  const loading = result.key !== key
  return { data: result.data, error: loading ? null : result.error, loading, reload, setData }
}
