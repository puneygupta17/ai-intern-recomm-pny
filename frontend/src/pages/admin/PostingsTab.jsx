/** FR-A-03, FR-A-07: approve or reject pending postings; unpublish open ones. */
import { useState } from 'react'

import api from '../../api/client.js'
import Alert from '../../components/Alert.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import InternshipMeta from '../../components/InternshipMeta.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import Pagination from '../../components/Pagination.jsx'
import ReasonDialog from '../../components/ReasonDialog.jsx'
import SkillChips from '../../components/SkillChips.jsx'
import { useSingleFlight } from '../../components/useSingleFlight.js'
import { useApi } from '../../hooks/useApi.js'
import { label } from '../../utils/format.js'

export default function PostingsTab() {
  const [status, setStatus] = useState('pending_approval')
  const [page, setPage] = useState(1)
  const [dialog, setDialog] = useState(null) // { posting, action: 'reject' | 'unpublish' }
  const [expanded, setExpanded] = useState(null)
  const [actionError, setActionError] = useState(null)
  const { data, error, loading, reload } = useApi(
    (signal) => api.get('/admin/internships', { params: { status, page, size: 10 }, signal }).then((r) => r.data), [status, page])

  const [busy, once] = useSingleFlight()

  const act = (path, body) =>
    once(async () => {
      setActionError(null)
      try {
        await api.post(path, body)
        if (page > 1 && data.items.length === 1) setPage(page - 1) // that was the last one on this page
        else reload()
      } catch (err) {
        setActionError(err)
      }
    })

  return (
    <section className="space-y-3" aria-label="Postings">
      <label className="flex items-center gap-2 text-sm text-slate-600">
        Show
        <select className="input w-48 py-1" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
          {['pending_approval', 'open', 'rejected', 'closed'].map((s) => <option key={s} value={s}>{label(s)}</option>)}
        </select>
      </label>
      {actionError && <Alert kind="error">{actionError.message}</Alert>}
      {loading && !data && <LoadingState variant="rows" />}
      {error && <ErrorState error={error} onRetry={reload} />}
      {data && (data.total === 0 ? <EmptyState title={`No ${label(status).toLowerCase()} postings`} /> : (
        <>
          <ul className="space-y-2">
            {data.items.map((p) => (
              <li key={p.id} className="card py-3">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0 text-sm wrap-anywhere">
                    <p className="font-medium">{p.title} · {p.company.name}</p>
                    <InternshipMeta internship={p} />
                    <p className="text-slate-600">Posted by {p.posted_by.full_name} ({p.posted_by.email})</p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button type="button" className="btn-link" aria-expanded={expanded === p.id} onClick={() => setExpanded(expanded === p.id ? null : p.id)}>
                      {expanded === p.id ? 'Hide details' : 'Details'}
                    </button>
                    {p.status === 'pending_approval' && (
                      <>
                        <button type="button" className="btn-primary" disabled={busy || loading} onClick={() => act(`/admin/internships/${p.id}/approve`)}>Approve</button>
                        <button type="button" className="btn-secondary" disabled={busy || loading} onClick={() => setDialog({ posting: p, action: 'reject' })}>Reject</button>
                      </>
                    )}
                    {p.status === 'open' && (
                      <button type="button" className="btn-secondary" disabled={busy || loading} onClick={() => setDialog({ posting: p, action: 'unpublish' })}>Unpublish</button>
                    )}
                  </div>
                </div>
                {expanded === p.id && (
                  <div className="mt-3 space-y-2 border-t border-slate-100 pt-3 text-sm wrap-anywhere">
                    <p className="whitespace-pre-line text-slate-700">{p.description}</p>
                    <SkillChips skills={p.required_skills} label="Required skills" />
                    <SkillChips skills={p.preferred_skills} label="Preferred skills" />
                  </div>
                )}
              </li>
            ))}
          </ul>
          <Pagination page={data.page} size={data.size} total={data.total} onChange={setPage} />
        </>
      ))}
      {dialog && (
        <ReasonDialog
          title={dialog.action === 'reject' ? `Reject "${dialog.posting.title}"?` : `Unpublish "${dialog.posting.title}"?`}
          actionLabel={dialog.action === 'reject' ? 'Reject posting' : 'Unpublish'}
          required={dialog.action === 'reject'}
          onClose={() => setDialog(null)}
          onConfirm={(reason) => { const d = dialog; setDialog(null); act(`/admin/internships/${d.posting.id}/${d.action}`, { reason }) }}
        />
      )}
    </section>
  )
}
