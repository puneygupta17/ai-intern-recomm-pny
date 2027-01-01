/** Other searches to offer when one found nothing, or almost nothing. The list of skills is loaded only then, and once. */
import { useEffect, useState } from 'react'

import api from '../api/client'
import { suggestions } from '../utils/suggest'

const SIZE = 100 // the API's limit per page
let cached = null

async function loadSkills() {
  const first = (await api.get('/skills', { params: { page: 1, size: SIZE } })).data
  const pages = Array.from({ length: Math.ceil(first.total / SIZE) - 1 }, (_, n) => api.get('/skills', { params: { page: n + 2, size: SIZE } }))
  return [first, ...(await Promise.all(pages)).map((r) => r.data)].flatMap((page) => page.items.map((s) => s.name))
}
function skillNames() {
  cached ??= loadSkills().catch(() => {
    cached = null // let a later search try again
    return []
  })
  return cached
}

/** `query` is that search, or '' when there is no such search. `options` comes from /meta/options. */
export function useSuggestions(query, options) {
  const [skills, setSkills] = useState([])
  useEffect(() => {
    if (!query) return
    let current = true
    skillNames().then((names) => { if (current) setSkills(names) })
    return () => { current = false }
  }, [query])
  if (!query) return []
  return suggestions(query, [...skills, ...(options?.categories ?? []).map((x) => x.name), ...(options?.cities ?? []).map((x) => x.name)])
}
