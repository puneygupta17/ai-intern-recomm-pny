/** FR-S-12: the saved list, newest first; closed postings stay listed with their reason. */
import { useState } from 'react'
import { Link } from 'react-router'

import api from '../../api/client.js'
import Alert from '../../components/Alert.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import ListingCard from '../../components/ListingCard.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import Pagination from '../../components/Pagination.jsx'
import { useApi } from '../../hooks/useApi.js'
import { setSaved } from '../../utils/internships.js'
import { scrollToTop } from '../../utils/scroll.js'

export default function Saved() {
  const [page, setPage] = useState(1)
  const [actionError, setActionError] = useState(null)
  const { data, error, loading, reload, setData } = useApi(
    (signal) => api.get('/students/me/saved', { params: { page, size: 10 }, signal }).then((r) => r.data), [page])

  async function onToggleSave(listing) {
    setActionError(null)
    try {
      await setSaved(listing.id, false, 'saved')
      if (page > 1 && data.items.length === 1) setPage(page - 1) // that was the last one on this page
      else {
        setData((d) => ({ ...d, items: d.items.map((x) => (x.id === listing.id ? { ...x, saved: false } : x)) }))
        reload()
      }
    } catch (err) {
      setActionError(err)
    }
  }

  function goToPage(number) {
    setPage(number)
    scrollToTop()
  }

  if (loading && !data) return <LoadingState heading />
  if (error) return <ErrorState error={error} onRetry={reload} />
  return (
    <div className="space-y-4">
      <h1 className="page-title">Saved internships</h1>
      {actionError && <div className="sticky top-16 z-10 lg:top-4"><Alert kind="error">{actionError.message}</Alert></div>}
      {data.total === 0 ? (
        <EmptyState title="Nothing saved yet" message="Save internships from your recommendations or search results to compare them later."
          action={<Link to="/student/recommendations" className="btn-primary">See recommendations</Link>} />
      ) : (
        <>
          <ul className="space-y-3">
            {data.items.map((l) => <li key={l.id}><ListingCard listing={l} source="saved" onToggleSave={onToggleSave} /></li>)}
          </ul>
          <Pagination page={data.page} size={data.size} total={data.total} onChange={goToPage} />
        </>
      )}
    </div>
  )
}
