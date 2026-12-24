/** Wireframe §8.11 (FR-R-08, FR-R-10): applicants ranked by match, with status changes. */
import { useState } from 'react'
import { Link, useParams } from 'react-router'

import api, { downloadFile } from '../../api/client.js'
import Alert from '../../components/Alert.jsx'
import ApplicantDetailModal from '../../components/ApplicantDetailModal.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import Pagination from '../../components/Pagination.jsx'
import StatusBadge from '../../components/StatusBadge.jsx'
import { useApi } from '../../hooks/useApi.js'
import { nextStatuses } from '../../utils/applications.js'
import { formatDate, label } from '../../utils/format.js'

export default function Applicants() {
  const { id } = useParams()
  const [sort, setSort] = useState('match')
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [viewing, setViewing] = useState(null)
  const [actionError, setActionError] = useState(null)
  const [busyId, setBusyId] = useState(null)

  const posting = useApi((signal) => api.get(`/recruiter/internships/${id}`, { signal }).then((r) => r.data), [id])
  const list = useApi(
    (signal) => api.get(`/recruiter/internships/${id}/applicants`,
      { params: { sort, status: status || undefined, page, size: 20 }, signal }).then((r) => r.data),
    [id, sort, status, page])

  async function changeStatus(applicant, next) {
    if (!next) return
    setBusyId(applicant.application_id)
    setActionError(null)
    try {
      const { data } = await api.patch(`/recruiter/applications/${applicant.application_id}/status`, { status: next })
      list.setData((d) => ({ ...d, items: d.items.map((a) => (a.application_id === data.application_id ? data : a)) }))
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
        <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-2 text-sm text-slate-600">
            Sort
            <select className="input w-40 py-1" value={sort} onChange={(e) => { setSort(e.target.value); setPage(1) }}>
              <option value="match">Best match</option>
              <option value="applied_at">Date applied</option>
            </select>
          </label>
          <label className="flex items-center gap-2 text-sm text-slate-600">
            Status
            <select className="input w-40 py-1" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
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
            <table className="w-full text-sm">
              <caption className="sr-only">Applicants ranked by {sort === 'match' ? 'match score' : 'date applied'}</caption>
              <thead className="text-left text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th scope="col" className="px-4 py-2">#</th>
                  <th scope="col" className="px-4 py-2">Applicant</th>
                  <th scope="col" className="px-4 py-2">Match</th>
                  <th scope="col" className="px-4 py-2">Skills</th>
                  <th scope="col" className="px-4 py-2">Status</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((a, k) => (
                  <tr key={a.application_id} className="border-t border-slate-100 align-top">
                    <td className="px-4 py-3 text-slate-500">{(data.page - 1) * data.size + k + 1}</td>
                    <td className="px-4 py-3">
                      <p className="font-medium">{a.student.full_name}</p>
                      <p className="text-slate-600">
                        {[a.student.degree?.name, a.student.branch?.name, a.student.year_of_study && `Y${a.student.year_of_study}`,
                          a.student.cgpa != null && a.student.cgpa].filter(Boolean).join(' · ')}
                      </p>
                      <p className="text-xs text-slate-500">Applied {formatDate(a.applied_at)}</p>
                    </td>
                    <td className="px-4 py-3 font-semibold">{a.match.score_percent}%</td>
                    <td className="px-4 py-3">
                      <p className="text-green-800">✓ {a.match.matched_skills.length} matched</p>
                      {a.match.missing_skills.length > 0 && (
                        <p className="text-amber-900">✗ {a.match.missing_skills.map((s) => s.name).join(', ')}</p>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-col items-start gap-2">
                        <StatusBadge status={a.status} />
                        <span className="flex gap-2">
                          <button type="button" className="btn-secondary py-1" aria-label={`View ${a.student.full_name}`}
                            onClick={() => setViewing(a.application_id)}>View</button>
                          <button type="button" className="btn-secondary py-1" aria-label={`Download CV of ${a.student.full_name}`}
                            onClick={() => downloadCv(a)}>CV</button>
                        </span>
                        {nextStatuses(a.status).length > 0 && (
                          <label className="text-xs text-slate-600">
                            <span className="sr-only">Change status of {a.student.full_name}</span>
                            <select className="input w-40 py-1" value="" disabled={busyId === a.application_id}
                              onChange={(e) => changeStatus(a, e.target.value)}>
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
      {viewing && <ApplicantDetailModal applicationId={viewing} onClose={() => { setViewing(null); list.reload() }} />}
    </div>
  )
}
