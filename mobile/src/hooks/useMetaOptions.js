/** Degrees, branches, categories, cities and work modes for forms. Loaded once per page load and shared. */
import { useApi } from './useApi.js'
import api from '../api/client.js'

let cached = null

export function loadMetaOptions() {
  if (!cached) {
    cached = api.get('/meta/options').then((r) => r.data).catch((err) => {
      cached = null // let a later call retry
      throw err
    })
  }
  return cached
}

export function useMetaOptions() {
  return useApi(() => loadMetaOptions(), [])
}
