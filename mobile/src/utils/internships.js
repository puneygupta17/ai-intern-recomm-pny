/** Small API helpers shared by student pages. `source` feeds the interaction log (FR-E-08). */
import api from '../api/client.js'

export function setSaved(internshipId, saved, source) {
  return saved
    ? api.put(`/internships/${internshipId}/save`, null, { params: { source } })
    : api.delete(`/internships/${internshipId}/save`)
}

export const SOURCES = ['recommendation', 'search', 'saved', 'direct']

export function sourceOf(params) {
  const s = params.get('source')
  return SOURCES.includes(s) ? s : 'direct'
}
