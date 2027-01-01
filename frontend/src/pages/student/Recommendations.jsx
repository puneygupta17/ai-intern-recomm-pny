/** Wireframe §8.6 (FR-S-08, FR-S-13, FR-E-10). */
import { useState } from 'react'
import { Link } from 'react-router'

import api from '../../api/client.js'
import Alert from '../../components/Alert.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import RecommendationCard from '../../components/RecommendationCard.jsx'
import { useApi } from '../../hooks/useApi.js'
import { useBusy } from '../../hooks/useBusy.js'
import { setSaved } from '../../utils/internships.js'

export default function Recommendations() {
  const { data, error, loading, reload, setData } = useApi(
    (signal) => api.get('/students/me/recommendations', { signal }).then((r) => r.data), [])
  const [busy, run] = useBusy() // internship ids with a request in flight
  const [actionError, setActionError] = useState(null)
  const [dismissed, setDismissed] = useState(null) // { item, index } of the last "Not interested", for Undo

  const act = (item, action) =>
    run(item.internship.id, async () => {
      setActionError(null)
      try {
        await action()
      } catch (err) {
        setActionError(err)
      }
    })

  const onToggleSave = (item) =>
    act(item, async () => {
      const id = item.internship.id
      const saved = !item.saved
      await setSaved(id, saved, 'recommendation')
      setData((d) => ({ ...d, items: d.items.map((x) => (x.internship.id === id ? { ...x, saved } : x)) }))
    })

  const onDismiss = (item) =>
    act(item, async () => {
      await api.post(`/internships/${item.internship.id}/dismiss`, {}, { params: { source: 'recommendation' } })
      setDismissed({ item, index: data.items.indexOf(item) })
      setData((d) => ({ ...d, items: d.items.filter((x) => x.internship.id !== item.internship.id) }))
    })

  const onUndo = () =>
    act(dismissed.item, async () => {
      const { item, index } = dismissed
      await api.delete(`/internships/${item.internship.id}/dismiss`)
      setData((d) => ({ ...d, items: [...d.items.slice(0, index), item, ...d.items.slice(index)] }))
      setDismissed((last) => (last?.item === item ? null : last)) // a later removal keeps its own Undo
    })

  if (loading) return <LoadingState label="Finding your best matches…" heading />
  if (error) return <ErrorState title="Couldn't load recommendations." error={error} onRetry={reload} />

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="page-title">Recommended for you ({data.items.length})</h1>
          <p className="text-sm text-slate-600">Internships in India only.</p>
        </div>
        <button type="button" className="btn-secondary" onClick={reload}>Refresh</button>
      </div>
      {data.cold_start && data.items.length > 0 && (
        <Alert kind="info">
          New here? These matches are based on your profile. Once you have viewed, saved or applied to five internships,
          what similar students engaged with is used too.
        </Alert>
      )}
      {(actionError || dismissed) && (
        // Sticky: the card that was tapped can be far below the top of the page
        <div className="sticky top-16 z-10 space-y-2 lg:top-4">
          {actionError && <Alert kind="error">{actionError.message}</Alert>}
          {dismissed && (
            <Alert kind="info">
              Removed “{dismissed.item.internship.title}”.{' '}
              <button type="button" className="tap-area font-medium underline" disabled={busy.has(dismissed.item.internship.id)} onClick={onUndo}>Undo</button>
            </Alert>
          )}
        </div>
      )}

      {data.items.length === 0 ? (
        data.reason === 'PROFILE_INCOMPLETE' ? (
          <EmptyState title="Complete your profile to get recommendations"
            message="Add at least a few skills or interests so we can match you."
            action={<Link to="/student/profile" className="btn-primary">Go to profile</Link>} />
        ) : (
          <EmptyState title="No open internships match your eligibility right now"
            message="Check back later, or search all internships, including ones you're not yet eligible for."
            action={<Link to="/student/internships" className="btn-primary">Search internships</Link>} />
        )
      ) : (
        <ul className="space-y-4">
          {data.items.map((item, n) => (
            <li key={item.internship.id}>
              <RecommendationCard item={item} best={n === 0} busy={busy.has(item.internship.id)} onToggleSave={onToggleSave} onDismiss={onDismiss} />
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
