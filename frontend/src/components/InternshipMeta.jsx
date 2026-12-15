import { formatDate, location, money, months } from '../utils/format.js'

/** "Pune (hybrid) · ₹15,000/month · 3 months · Apply by 20 Feb 2027" */
export default function InternshipMeta({ internship }) {
  // Imported postings don't list stipend, duration or a deadline, so those parts are left out (not shown as 0).
  const items = [
    location(internship),
    internship.stipend_monthly != null && `${money(internship.stipend_monthly)}/month`,
    internship.duration_months != null && months(internship.duration_months),
    internship.deadline && `Apply by ${formatDate(internship.deadline)}`,
    internship.external_url && 'Listed on the company’s site',
  ].filter(Boolean)
  return <p className="text-sm text-slate-600">{items.join(' · ')}</p>
}
