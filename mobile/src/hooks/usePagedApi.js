/**
 * A list that grows with "Load more". A reload asks for as many items as are on screen (up to the API's limit
 * of 100), so coming back to a tab does not shorten the list. Returns useApi's values plus hasMore, loadMore.
 */
import { useCallback, useRef, useState } from 'react'

import api from '../api/client'
import { useApi } from './useApi'

const MAX_SIZE = 100

export function usePagedApi(path, params = {}, size = 10) {
  const key = JSON.stringify(params)
  const shown = useRef({ key, count: 0 })
  const latestKey = useRef(key)
  const busy = useRef(false)
  const [loadingMore, setLoadingMore] = useState(false)
  const [moreError, setMoreError] = useState(null)

  const list = useApi(async (signal) => {
    latestKey.current = key
    setMoreError(null)
    const count = shown.current.key === key ? shown.current.count : 0
    const wanted = Math.min(MAX_SIZE, Math.max(size, Math.ceil(count / size) * size))
    const { data } = await api.get(path, { params: { ...params, page: 1, size: wanted }, signal })
    shown.current = { key, count: data.items.length }
    return { ...data, filtersKey: key } // which filters these items belong to
  }, [path, key, size])
  const { data, setData } = list
  // After a change of filters the old items stay on screen until the new ones arrive, or if that fails.
  const current = Boolean(data) && data.filtersKey === key

  const loadMore = useCallback(async () => {
    if (busy.current || !current) return
    busy.current = true
    setLoadingMore(true)
    setMoreError(null)
    try {
      // Rounding down fetches the last page again if items were removed; repeated items are dropped below.
      const page = Math.floor(data.items.length / size) + 1
      const { data: next } = await api.get(path, { params: { ...JSON.parse(key), page, size } })
      if (latestKey.current !== key) return // the filters changed meanwhile
      const have = new Set(data.items.map((x) => x.id))
      const items = [...data.items, ...next.items.filter((x) => !have.has(x.id))]
      shown.current = { key, count: items.length }
      setData((d) => {
        const known = new Set(d.items.map((x) => x.id))
        return { ...d, total: next.total, items: [...d.items, ...next.items.filter((x) => !known.has(x.id))] }
      })
    } catch (error) {
      setMoreError(error)
    } finally {
      busy.current = false
      setLoadingMore(false)
    }
  }, [current, data, key, path, setData, size])

  return { ...list, hasMore: current && data.items.length < data.total, loadMore, loadingMore, moreError }
}
