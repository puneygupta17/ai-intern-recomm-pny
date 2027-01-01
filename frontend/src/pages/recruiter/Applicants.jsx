/** Wireframe §8.11 (FR-R-08, FR-R-10): applicants ranked by match, with status changes. */
import { useState } from 'react'
import { Link, useParams } from 'react-router'

import api, { downloadFile } from '../../api/client.js'
import Alert from '../../components/Alert.jsx'
import ApplicantDetailModal from '../../components/ApplicantDetailModal.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import Modal from '../../components/Modal.jsx'
import Pagination from '../../components/Pagination.jsx'
import StatusBadge from '../../components/StatusBadge.jsx'
import { useApi } from '../../hooks/useApi.js'
import { nextStatuses } from '../../utils/applications.js'
import { formatDate, label } from '../../utils/format.js'

// A change cannot be taken back. From "shortlisted" on, the student can no longer withdraw (OI-4).
const CONFIRM = ['shortlisted', 'selected', 'rejected']

export default function Applicants() {
  const { id } = useParams()
  const [sort, setSort] = useState('match')
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [viewing, setViewing] = useState(null)
  const [actionError, setActionError] = useState(null)
  const [busyId, setBusyId] = useState(null)
  const [confirming, setConfirming] = useState(null) // { applicant, next } waiting for a yes

  const posting = useApi((signal) => api.get(`/recruiter/internships/${id}`, { signal }).then((r) => r.data), [id])
  const list = useApi(
    (signal) => api.get(`/recruiter/internships/${id}/applicants`,
      { params: { sort, status: status || undefined, page, size: 20 }, signal }).then((r) => r.data),
    [id, sort, status, page])

  function chooseStatus(applicant, next) {
    if (CONFIRM.includes(next)) setConfirming({ applicant, next })
    else if (next) changeStatus(applicant, next)
  }

  async function changeStatus(applicant, next) {
    setConfirming(null)
    setBusyId(applicant.application_id)
    setActionError(null)
    try {
      const { data } = await api.patch(`/recruiter/applications/${applicant.application_id}/status`, { status: next })
      // With a status filter the applicant no longer belongs in the list, and the total changes: load it again
      if (status) list.reload()
      else list.setData((d) => ({ ...d, items: d.items.map((a) => (a.application_id === data.application_id ? data : a)) }))
    } catch (err) {
      setActionError(err)
    } finally {
      setBusyId(null)
    }
  }

  async function downloadCv(applicant) {
    setActionError(null)
    try {
      await downloadFile(`/recruiter/applications/${applicant.application_id}/resume`, `resume-${applicant.student.full_name}.pdf`)
    } catch (err) {
      setActionError(err.status === 404 ? { message: `${applicant.student.full_name} has not uploaded a resume.` } : err)
    }
  }

  if (posting.error) return <ErrorState error={posting.error} onRetry={posting.reload} />
  const data = list.data
  return (
    <div className="space-y-4">
      <Link to="/recruiter" className="btn-link">← My postings</Link>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h1 className="page-title">
          Applicants{posting.data ? ` — ${posting.data.title}` : ''}{data ? ` (${data.total})` : ''}
        </h1>
        <div className="grid w-full grid-cols-2 gap-3 sm:flex sm:w-auto sm:flex-wrap sm:items-center">
          <label className="flex flex-col gap-1 text-sm text-slate-600 sm:flex-row sm:items-center sm:gap-2">
            Sort
            <select className="input w-full py-1 sm:w-40" value={sort} onChange={(e) => { setSort(e.target.value); setPage(1) }}>
              <option value="match">Best match</option>
              <option value="applied_at">Date applied</option>
            </select>
          </label>
          <label className="flex flex-col gap-1 text-sm text-slate-600 sm:flex-row sm:items-center sm:gap-2">
            Status
            <select className="input w-full py-1 sm:w-40" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
              <option value="">All</option>
              {['applied', 'under_review', 'shortlisted', 'selected', 'rejected', 'withdrawn'].map((s) => <option key={s} value={s}>{label(s)}</option>)}
            </select>
          </label>
        </div>
      </div>
      <p className="text-sm text-slate-600">
        Ranking uses skills, education and profile similarity only. Names, browsing activity and other personal details are not used.
      </p>
      {actionError && <Alert kind="error">{actionError.message}</Alert>}
      {list.loading && !data && <LoadingState label="Ranking applicants…" variant="table" />}
      {list.error && <ErrorState error={list.error} onRetry={list.reload} />}
      {data && (data.total === 0 ? (
        <EmptyState title="No applicants here yet" message={status ? 'No applicants have this status.' : 'Applications appear here as students apply.'} />
      ) : (
        <>
          <div className="relative overflow-x-auto rounded-xl bg-surface shadow-card">
            <table role="table" className="table-stack w-full text-sm">
              <caption className="sr-only">Applicants ranked by {sort === 'match' ? 'match score' : 'date applied'}</caption>
              <thead role="rowgroup" className="text-left text-xs uppercase tracking-wide text-slate-500">
                <tr role="row">
                  <th scope="col" role="columnheader" className="px-4 py-2 max-md:hidden">#</th>
                  <th scope="col" role="columnheader" className="px-4 py-2">Applicant</th>
                  <th scope="col" role="columnheader" className="px-4 py-2">Match</th>
                  <th scope="col" role="columnheader" className="px-4 py-2">Skills</th>
                  <th scope="col" role="columnheader" className="px-4 py-2">Status</th>
                </tr>
              </thead>
              <tbody role="rowgroup">
                {data.items.map((a, k) => (
                  <tr role="row" key={a.application_id} className="border-t border-slate-100 align-top">
                    {/* Phones: the number goes in front of the name instead of on a line of its own */}
                    <td role="cell" className="px-4 py-3 text-slate-500 max-md:hidden!">{(data.page - 1) * data.size + k + 1}</td>
                    <td role="cell" className="px-4 py-3">
                      <p className="font-medium"><span className="font-normal text-slate-500 md:hidden">{(data.page - 1) * data.size + k + 1}. </span>{a.student.full_name}</p>
                      <p className="text-slate-600">
                        {[a.student.degree?.name, a.student.branch?.name, a.student.year_of_study && `Y${a.student.year_of_study}`,
                          a.student.cgpa != null && a.student.cgpa].filter(Boolean).join(' · ')}
                      </p>
                      <p className="text-xs text-slate-500">Applied {formatDate(a.applied_at)}</p>
                    </td>
                    <td role="cell" data-label="Match" className="px-4 py-3"><span className="font-semibold">{a.match.score_percent}%</span></td>
                    <td role="cell" data-label="Skills" className="px-4 py-3">
                      <p className="text-green-800">✓ {a.match.matched_skills.length} matched</p>
                      {a.match.missing_skills.length > 0 && (
                        <p className="text-amber-900">✗ {a.match.missing_skills.map((s) => s.name).join(', ')}</p>
                      )}
                    </td>
                    <td role="cell" className="px-4 py-3">
                      <div className="flex flex-wrap items-center gap-2 md:flex-col md:items-start">
                        <div className="w-full md:w-auto"><StatusBadge status={a.status} /></div>
                        <span className="flex gap-2">
                          <button type="button" className="btn-secondary py-1" aria-label={`View ${a.student.full_name}`}
                            onClick={() => setViewing(a.application_id)}>View</button>
                          <button type="button" className="btn-secondary py-1" aria-label={`Download CV of ${a.student.full_name}`}
                            onClick={() => downloadCv(a)}>CV</button>
                        </span>
                        {nextStatuses(a.status).length > 0 && (
                          <label className="flex-1 text-xs text-slate-600 md:flex-none">
                            <span className="sr-only">Change status of {a.student.full_name}</span>
                            <select className="input w-full py-1 md:w-40" value="" disabled={busyId === a.application_id}
                              onChange={(e) => chooseStatus(a, e.target.value)}>
                              <option value="">Move to…</option>
                              {nextStatuses(a.status).map((s) => <option key={s} value={s}>{label(s)}</option>)}
                            </select>
                          </label>
                        )}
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
      {confirming && (
        <Modal title={`Move to ${label(confirming.next)}?`} onClose={() => setConfirming(null)}>
          <p className="text-sm text-slate-700">
            <strong>{confirming.applicant.student.full_name}</strong> sees the new status, and you cannot move them back.
          </p>
          <div className="mt-5 flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setConfirming(null)}>Cancel</button>
            <button type="button" className={confirming.next === 'rejected' ? 'btn-danger' : 'btn-primary'}
              onClick={() => changeStatus(confirming.applicant, confirming.next)}>
              Move to {label(confirming.next)}
            </button>
          </div>
        </Modal>
      )}
      {viewing && <ApplicantDetailModal applicationId={viewing} onClose={() => { setViewing(null); list.reload() }} />}
    </div>
  )
}
