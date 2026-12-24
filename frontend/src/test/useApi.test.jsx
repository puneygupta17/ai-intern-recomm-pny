/** useApi: loading → data, errors, reload, and a stale response never overwriting a newer one. */
import { act, renderHook, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { useApi } from '../hooks/useApi.js'

function deferred() {
  let resolve
  const promise = new Promise((r) => { resolve = r })
  return { promise, resolve }
}

describe('useApi', () => {
  it('loads data, then reloads on demand', async () => {
    const load = vi.fn().mockResolvedValueOnce('first').mockResolvedValueOnce('second')
    const { result } = renderHook(() => useApi(load, []))
    expect(result.current.loading).toBe(true)
    await waitFor(() => expect(result.current.data).toBe('first'))
    expect(result.current.loading).toBe(false)
    act(() => result.current.reload())
    expect(result.current.loading).toBe(true)
    expect(result.current.data).toBe('first') // old data stays visible while reloading
    await waitFor(() => expect(result.current.data).toBe('second'))
    expect(load).toHaveBeenCalledTimes(2)
  })

  it('exposes the error and clears it on the next successful load', async () => {
    const load = vi.fn().mockRejectedValueOnce({ code: 'X', message: 'boom' }).mockResolvedValueOnce('ok')
    const { result } = renderHook(() => useApi(load, []))
    await waitFor(() => expect(result.current.error).toMatchObject({ message: 'boom' }))
    act(() => result.current.reload())
    await waitFor(() => expect(result.current.data).toBe('ok'))
    expect(result.current.error).toBeNull()
  })

  it('aborts the old request and ignores its late answer when deps change', async () => {
    const slow = deferred()
    const fast = deferred()
    const signals = []
    const { result, rerender } = renderHook(({ q }) => useApi((signal) => {
      signals.push(signal)
      return q === 'a' ? slow.promise : fast.promise
    }, [q]), { initialProps: { q: 'a' } })
    rerender({ q: 'b' })
    fast.resolve('answer for b')
    await waitFor(() => expect(result.current.data).toBe('answer for b'))
    expect(signals[0].aborted).toBe(true)
    slow.resolve('stale answer for a')
    await new Promise((r) => setTimeout(r, 10))
    expect(result.current.data).toBe('answer for b')
  })

  it('lets the page update the data locally (setData)', async () => {
    const { result } = renderHook(() => useApi(() => Promise.resolve({ n: 1 }), []))
    await waitFor(() => expect(result.current.data).toEqual({ n: 1 }))
    act(() => result.current.setData((d) => ({ n: d.n + 1 })))
    expect(result.current.data).toEqual({ n: 2 })
  })
  it('runs a load again when the data changes locally while it is in flight', async () => {
    const stale = deferred()
    const load = vi.fn().mockResolvedValueOnce('applied').mockReturnValueOnce(stale.promise).mockResolvedValueOnce('under review')
    const { result } = renderHook(() => useApi(load, []))
    await waitFor(() => expect(result.current.data).toBe('applied'))
    act(() => result.current.reload())
    act(() => result.current.setData('under review'))
    await act(async () => stale.resolve('applied')) // answered before the change, arrives after it
    await waitFor(() => expect(result.current.loading).toBe(false))
    expect(result.current.data).toBe('under review')
    expect(load).toHaveBeenCalledTimes(3)
  })
})
