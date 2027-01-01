/** Wireframe §8.9 (FR-S-15): status, history, and withdraw before shortlisting (OI-4). */
import { useState } from 'react'
import { Link } from 'react-router'

import api from '../../api/client.js'
import Alert from '../../components/Alert.jsx'
import ApplicationRows from '../../components/ApplicationRows.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import Modal from '../../components/Modal.jsx'
import Pagination from '../../components/Pagination.jsx'
import { useApi } from '../../hooks/useApi.js'
import { label } from '../../utils/format.js'
import { scrollToTop } from '../../utils/scroll.js'

const STATUSES = ['applied', 'under_review', 'shortlisted', 'selected', 'rejected', 'withdrawn']

export default function Applications() {
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [open, setOpen] = useState(null) // application id whose history is shown
  const [withdrawing, setWithdrawing] = useState(null)
  const [actionError, setActionError] = useState(null)
  const { data, error, loading, reload, setData } = useApi(
    (signal) => api.get('/students/me/applications', { params: { status: status || undefined, page, size: 20 }, signal }).then((r) => r.data),
    [status, page])

  function goToPage(number) {
    setPage(number)
    scrollToTop()
  }

  async function withdraw() {
    const app = withdrawing
    setWithdrawing(null)
    setActionError(null)
    try {
      const { data: updated } = await api.post(`/applications/${app.id}/withdraw`)
      setData((d) => ({ ...d, items: d.items.map((a) => (a.id === updated.id ? updated : a)) }))
    } catch (err) {
      setActionError(err)
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h1 className="page-title">My applications</h1>
        <div className="flex items-center gap-2">
          <label htmlFor="status" className="text-sm text-slate-600">Status</label>
          <select id="status" className="input w-44 py-1" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
            <option value="">All statuses</option>
            {STATUSES.map((s) => <option key={s} value={s}>{label(s)}</option>)}
          </select>
        </div>
      </div>
      {actionError && <div className="sticky top-16 z-10 lg:top-4"><Alert kind="error">{actionError.message}</Alert></div>}
      {loading && !data && <LoadingState variant="table" />}
      {error && <ErrorState error={error} onRetry={reload} />}
      {data && !error && (data.total === 0 ? (
        <EmptyState title={status ? 'No applications with this status' : 'No applications yet'}
          action={!status && <Link to="/student/recommendations" className="btn-primary">Find internships</Link>} />
      ) : (
        <>
          <div className="relative overflow-x-auto rounded-xl bg-surface shadow-card">
            <table role="table" className="table-stack w-full text-sm">
              <caption className="sr-only">Your applications</caption>
              <thead role="rowgroup" className="text-left text-xs uppercase tracking-wide text-slate-500">
                <tr role="row">
                  <th role="columnheader" scope="col" className="px-4 py-2">Internship</th>
                  <th role="columnheader" scope="col" className="px-4 py-2">Applied</th>
                  <th role="columnheader" scope="col" className="px-4 py-2">Status</th>
                  <th role="columnheader" scope="col" className="px-4 py-2"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody role="rowgroup">
                {data.items.map((a) => (
                  <ApplicationRows key={a.id} app={a} open={open === a.id} onToggle={() => setOpen(open === a.id ? null : a.id)}
                    onWithdraw={() => setWithdrawing(a)} />
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={data.page} size={data.size} total={data.total} onChange={goToPage} />
        </>
      ))}
      {withdrawing && (
        <Modal title="Withdraw this application?" onClose={() => setWithdrawing(null)}>
          <p className="text-sm text-slate-700">
            You are withdrawing from <strong>{withdrawing.internship.title}</strong>. You won't be able to apply to it again.
          </p>
          <div className="mt-5 flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setWithdrawing(null)}>Keep application</button>
            <button type="button" className="btn-danger" onClick={withdraw}>Withdraw</button>
          </div>
        </Modal>
      )}
    </div>
  )
}
