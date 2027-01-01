/** FR-A-02: approve or reject recruiters. */
import { useState } from 'react'

import api from '../../api/client.js'
import Alert from '../../components/Alert.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import Pagination from '../../components/Pagination.jsx'
import ReasonDialog from '../../components/ReasonDialog.jsx'
import { useSingleFlight } from '../../components/useSingleFlight.js'
import { useApi } from '../../hooks/useApi.js'
import { formatDate, label } from '../../utils/format.js'

export default function RecruitersTab() {
  const [status, setStatus] = useState('pending')
  const [page, setPage] = useState(1)
  const [rejecting, setRejecting] = useState(null)
  const [actionError, setActionError] = useState(null)
  const { data, error, loading, reload } = useApi(
    (signal) => api.get('/admin/recruiters', { params: { status, page, size: 20 }, signal }).then((r) => r.data), [status, page])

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
    <section className="space-y-3" aria-label="Recruiters">
      <label className="flex items-center gap-2 text-sm text-slate-600">
        Show
        <select className="input w-40 py-1" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
          {['pending', 'approved', 'rejected'].map((s) => <option key={s} value={s}>{label(s)}</option>)}
        </select>
      </label>
      {actionError && <Alert kind="error">{actionError.message}</Alert>}
      {loading && !data && <LoadingState variant="rows" />}
      {error && <ErrorState error={error} onRetry={reload} />}
      {data && (data.total === 0 ? <EmptyState title={`No ${label(status).toLowerCase()} recruiters`} /> : (
        <>
          <ul className="space-y-2">
            {data.items.map((r) => (
              <li key={r.user.id} className="card flex flex-wrap items-center justify-between gap-3 py-3">
                <div className="min-w-0 text-sm wrap-anywhere">
                  <p className="font-medium">{r.user.full_name} · {r.company.name}</p>
                  <p className="text-slate-600">
                    {r.user.email}{r.company.website && <> · {r.company.website}</>}{r.job_title && <> · {r.job_title}</>} · registered {formatDate(r.created_at)}
                  </p>
                  {r.rejection_reason && <p className="text-red-800">Reason: {r.rejection_reason}</p>}
                </div>
                {r.approval_status === 'pending' && (
                  <div className="flex gap-2">
                    <button type="button" className="btn-primary" disabled={busy || loading} onClick={() => act(`/admin/recruiters/${r.user.id}/approve`)}>Approve</button>
                    <button type="button" className="btn-secondary" disabled={busy || loading} onClick={() => setRejecting(r)}>Reject</button>
                  </div>
                )}
              </li>
            ))}
          </ul>
          <Pagination page={data.page} size={data.size} total={data.total} onChange={setPage} />
        </>
      ))}
      {rejecting && (
        <ReasonDialog title={`Reject ${rejecting.user.full_name}?`} actionLabel="Reject recruiter" onClose={() => setRejecting(null)}
          onConfirm={(reason) => { setRejecting(null); act(`/admin/recruiters/${rejecting.user.id}/reject`, { reason }) }} />
      )}
    </section>
  )
}
