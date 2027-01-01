/** FR-R-09: an applicant's profile, cover note, history and resume, for the recruiter's own posting only. */
import { useState } from 'react'

import api, { downloadFile } from '../api/client.js'
import Alert from './Alert.jsx'
import ErrorState from './ErrorState.jsx'
import LoadingState from './LoadingState.jsx'
import Modal from './Modal.jsx'
import ScoreBreakdown from './ScoreBreakdown.jsx'
import SkillChips from './SkillChips.jsx'
import StatusBadge from './StatusBadge.jsx'
import { useApi } from '../hooks/useApi.js'
import { formatDate, label } from '../utils/format.js'

/** An address may hold "?" or "&", which would add fields (bcc, body) to a mailto: link unless encoded. */
const mailtoHref = (email) => `mailto:${encodeURIComponent(email).replaceAll('%40', '@')}`

export default function ApplicantDetailModal({ applicationId, onClose }) {
  const [downloadError, setDownloadError] = useState(null)
  const { data, error, loading, reload } = useApi(
    (signal) => api.get(`/recruiter/applications/${applicationId}`, { signal }).then((r) => r.data), [applicationId])

  return (
    <Modal title={data ? data.student.full_name : 'Applicant'} onClose={onClose}>
      {loading && <LoadingState variant="text" />}
      {error && <ErrorState error={error} onRetry={reload} />}
      {data && (
        <div className="space-y-4 text-sm">
          <div className="flex items-center justify-between gap-2">
            <p className="text-slate-700">
              {[data.student.degree?.name, data.student.branch?.name, data.student.year_of_study && `Year ${data.student.year_of_study}`,
                data.student.cgpa != null && `CGPA ${data.student.cgpa}`].filter(Boolean).join(' · ') || 'Education not given'}
              {data.student.institution && <><br />{data.student.institution}</>}
            </p>
            <StatusBadge status={data.status} />
          </div>
          <p className="wrap-anywhere">Contact: <a className="text-indigo-700 underline" href={mailtoHref(data.student.email)}>{data.student.email}</a></p>
          <div>
            <p className="mb-1 font-medium">Match {data.match.score_percent}%</p>
            <ScoreBreakdown score={data.match.score} contributions={data.match.contributions} />
          </div>
          <div className="space-y-1.5">
            <SkillChips skills={data.match.matched_skills} variant="have" label="Matching skills" />
            <SkillChips skills={data.match.missing_skills} variant="missing" label="Missing skills" />
          </div>
          <div>
            <p className="mb-1 font-medium">All skills</p>
            <SkillChips skills={data.skills} label="All of the applicant's skills" />
          </div>
          <div>
            <p className="mb-1 font-medium">Cover note</p>
            <p className="whitespace-pre-line text-slate-700 wrap-anywhere">{data.cover_note || 'None.'}</p>
          </div>
          <div>
            <p className="mb-1 font-medium">History</p>
            <ol className="space-y-0.5 text-slate-700">
              {data.history.map((h, k) => (
                <li key={k}>{formatDate(h.changed_at)}: {label(h.to_status)}{h.note ? ` — “${h.note}”` : ''}</li>
              ))}
            </ol>
          </div>
          {downloadError && (
            <Alert kind="error">{downloadError.status === 404 ? 'This applicant has not uploaded a resume.' : downloadError.message}</Alert>
          )}
          <div className="flex justify-end gap-2">
            <button type="button" className="btn-secondary"
              onClick={() => downloadFile(`/recruiter/applications/${applicationId}/resume`, `resume-${data.student.full_name}.pdf`).catch(setDownloadError)}>
              Download resume
            </button>
            <button type="button" className="btn-primary" onClick={onClose}>Close</button>
          </div>
        </div>
      )}
    </Modal>
  )
}
