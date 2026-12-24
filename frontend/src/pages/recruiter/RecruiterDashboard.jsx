/** Wireframe §8.10 (FR-R-06, FR-R-07): own postings with status and applicant counts. */
import { useState } from 'react'
import { Link } from 'react-router'

import api from '../../api/client.js'
import Alert from '../../components/Alert.jsx'
import ApprovalNotice from '../../components/ApprovalNotice.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import Modal from '../../components/Modal.jsx'
import Pagination from '../../components/Pagination.jsx'
import StatusBadge from '../../components/StatusBadge.jsx'
import { useApi } from '../../hooks/useApi.js'
import { formatDate, label } from '../../utils/format.js'

export default function RecruiterDashboard() {
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [closing, setClosing] = useState(null)
  const [actionError, setActionError] = useState(null)
  const me = useApi((signal) => api.get('/recruiters/me', { signal }).then((r) => r.data), [])
  const approved = me.data?.approval_status === 'approved'
  const postings = useApi(
    (signal) => (approved
      ? api.get('/recruiter/internships', { params: { status: status || undefined, page, size: 20 }, signal }).then((r) => r.data)
      : Promise.resolve(null)),
    [approved, status, page])

  async function close() {
    const p = closing
    setClosing(null)
    setActionError(null)
    try {
      await api.post(`/recruiter/internships/${p.id}/close`)
      postings.reload()
    } catch (err) {
      setActionError(err)
    }
  }

  if (me.loading) return <LoadingState variant="table" heading />
  if (me.error) return <ErrorState error={me.error} onRetry={me.reload} />
  if (!approved) return <ApprovalNotice recruiter={me.data} />

  const data = postings.data
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="page-title">My postings</h1>
          <p className="text-sm text-slate-600">{me.data.company.name}</p>
        </div>
        <div className="flex w-full items-center gap-2 sm:w-auto">
          <label htmlFor="p-status" className="sr-only">Filter by status</label>
          <select id="p-status" className="input min-w-0 flex-1 py-1.5 sm:w-44 sm:flex-none" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
            <option value="">All statuses</option>
            {['pending_approval', 'open', 'rejected', 'closed'].map((s) => <option key={s} value={s}>{label(s)}</option>)}
          </select>
          <Link to="/recruiter/internships/new" className="btn-primary shrink-0">+ New internship</Link>
        </div>
      </div>
      {actionError && <Alert kind="error">{actionError.message}</Alert>}
      {postings.loading && !data && <LoadingState variant="table" />}
      {postings.error && <ErrorState error={postings.error} onRetry={postings.reload} />}
      {data && (data.total === 0 ? (
        <EmptyState title="No postings yet" message="Create a posting; an admin reviews it before students can see it."
          action={<Link to="/recruiter/internships/new" className="btn-primary">Create a posting</Link>} />
      ) : (
        <>
          <div className="relative overflow-x-auto rounded-xl bg-surface shadow-card">
            <table role="table" className="table-stack w-full text-sm">
              <caption className="sr-only">Your internship postings</caption>
              <thead role="rowgroup" className="text-left text-xs uppercase tracking-wide text-slate-500">
                <tr role="row">
                  <th scope="col" role="columnheader" className="px-4 py-2">Title</th>
                  <th scope="col" role="columnheader" className="px-4 py-2">Status</th>
                  <th scope="col" role="columnheader" className="px-4 py-2">Deadline</th>
                  <th scope="col" role="columnheader" className="px-4 py-2">Applicants</th>
                  <th scope="col" role="columnheader" className="px-4 py-2"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody role="rowgroup">
                {data.items.map((p) => (
                  <tr role="row" key={p.id} className="border-t border-slate-100 align-top">
                    <td role="cell" className="px-4 py-3">
                      <p className="font-medium">{p.title}</p>
                      {p.rejection_reason && <p className="text-xs text-red-800">Reason: {p.rejection_reason}</p>}
                    </td>
                    <td role="cell" data-label="Status" className="px-4 py-3"><StatusBadge status={p.expired ? 'expired' : p.status} /></td>
                    <td role="cell" data-label="Deadline" className="px-4 py-3 whitespace-nowrap">{formatDate(p.deadline)}</td>
                    <td role="cell" data-label="Applicants" className="px-4 py-3">
                      {p.applicant_counts.total}
                      {p.applicant_counts.by_status.applied ? <span className="text-slate-500"> ({p.applicant_counts.by_status.applied} new)</span> : null}
                    </td>
                    <td role="cell" className="px-4 py-3 text-right whitespace-nowrap">
                      <div className="flex gap-2 md:justify-end">
                        {p.applicant_counts.total > 0 && <Link to={`/recruiter/internships/${p.id}/applicants`} className="btn-secondary py-1">Applicants</Link>}
                        {p.status !== 'closed' && <Link to={`/recruiter/internships/${p.id}/edit`} className="btn-secondary py-1">Edit</Link>}
                        {p.status === 'open' && <button type="button" className="btn-secondary py-1" onClick={() => setClosing(p)}>Close</button>}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={data.page} size={data.size} total={data.total} onChange={setPage} />
        </>
      ))}
      {closing && (
        <Modal title="Close this posting?" onClose={() => setClosing(null)}>
          <p className="text-sm text-slate-700">
            <strong>{closing.title}</strong> leaves search and recommendations at once. Existing applications stay and can still be updated.
          </p>
          <div className="mt-5 flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setClosing(null)}>Cancel</button>
            <button type="button" className="btn-danger" onClick={close}>Close posting</button>
          </div>
        </Modal>
      )}
    </div>
  )
}
