import { formatDate, location, money, months } from '../utils/format.js'

/** "Pune (hybrid) · ₹15,000/month · 3 months · Apply by 20 Feb 2027" */
export default function InternshipMeta({ internship }) {
  const items = [
    location(internship),
    `${money(internship.stipend_monthly)}/month`,
    months(internship.duration_months),
    `Apply by ${formatDate(internship.deadline)}`,
  ]
  return <p className="text-sm text-slate-600">{items.join(' · ')}</p>
}
