/** A search or saved-list result (wireframe §8.8). Ineligible postings say why (OI-1). */
import { Link } from 'react-router'

import InternshipMeta from './InternshipMeta.jsx'
import SkillChips from './SkillChips.jsx'

export default function ListingCard({ listing, source, onToggleSave, busy }) {
  const { eligibility } = listing
  return (
    <article className="card card-hover" aria-labelledby={`listing-${listing.id}`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 id={`listing-${listing.id}`} className="text-lg font-semibold">
            <Link to={`/student/internships/${listing.id}?source=${source}`} className="tap-area hover:underline">
              {listing.title}
            </Link>
          </h2>
          <p className="text-sm text-slate-700">
            {listing.company.name} · {listing.category.name}
          </p>
          <InternshipMeta internship={listing} />
        </div>
        <div className="flex gap-2">
          <button type="button" className="btn-secondary" disabled={busy} aria-pressed={listing.saved} onClick={() => onToggleSave(listing)}>
            {listing.saved ? '★ Saved' : '☆ Save'}
          </button>
          <Link to={`/student/internships/${listing.id}?source=${source}`} className="btn-primary">
            View
          </Link>
        </div>
      </div>
      <div className="mt-3">
        <SkillChips skills={listing.required_skills} label="Required skills" />
      </div>
      {listing.applied && <p className="mt-2 text-sm font-medium text-green-700">✓ You have applied</p>}
      {!eligibility.eligible && !listing.applied && (
        <p className="mt-2 text-sm text-amber-900">
          ⚠ Not eligible: {eligibility.reasons.map((r) => r.message).join(' ')}
        </p>
      )}
    </article>
  )
}
