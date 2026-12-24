import { Fragment } from 'react'

import { formatDate, location, money, months } from '../utils/format.js'
import { boardUrl, isImported } from '../utils/sources.js'

import BoardLink from './BoardLink.jsx'

/** "Pune (hybrid) · ₹15,000/month · 3 months · Apply by 20 Feb 2027" or, if imported, "Pune · via Himalayas" */
export default function InternshipMeta({ internship }) {
  const { source, stipend_monthly: stipend, duration_months: duration, deadline } = internship
  // We have no real stipend, duration or deadline for imported postings, so those parts are left out (not shown as 0).
  const items = isImported(source)
    ? [location(internship), boardUrl(source) ? <>via <BoardLink source={source} /></> : 'Listed on the company’s site']
    : [
      location(internship),
      stipend != null && `${money(stipend)}/month`,
      duration != null && months(duration),
      deadline && `Apply by ${formatDate(deadline)}`,
    ].filter(Boolean)
  return (
    <p className="text-sm text-slate-600">
      {items.map((item, n) => <Fragment key={n}>{n > 0 && ' · '}{item}</Fragment>)}
    </p>
  )
}
