/** What a pending or rejected recruiter sees instead of the postings (FR-R-02). */
import { Link } from 'react-router'

export default function ApprovalNotice({ recruiter }) {
  const rejected = recruiter.approval_status === 'rejected'
  return (
    <div className="card mx-auto max-w-xl text-center">
      <h1 className="section-title">{rejected ? 'Your recruiter account was not approved' : 'Your account is awaiting admin approval'}</h1>
      <p className="mt-2 text-sm text-slate-600">
        {rejected
          ? recruiter.rejection_reason || 'No reason was given.'
          : `An admin checks every recruiter for ${recruiter.company.name} before they can post internships. This page updates once you're approved.`}
      </p>
      <Link to="/recruiter/profile" className="btn-secondary mt-4">View company profile</Link>
    </div>
  )
}
