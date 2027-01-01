/**
 * One application in "My applications": a row, plus an expandable status-history row.
 * Below 768 px the rows stack (table-stack in index.css), hence the data-labels and explicit roles.
 */
import { Link } from 'react-router'

import StatusBadge from './StatusBadge.jsx'
import { formatDate, label } from '../utils/format.js'

const WITHDRAWABLE = ['applied', 'under_review'] // OI-4: only before shortlisting

export default function ApplicationRows({ app, open, onToggle, onWithdraw }) {
  return (
    <>
      <tr role="row" className="border-t border-slate-100 align-top">
        <td role="cell" className="px-4 py-3 wrap-anywhere">
          <Link to={`/student/internships/${app.internship.id}?source=direct`} className="tap-area font-medium hover:underline">{app.internship.title}</Link>
          <p className="text-slate-600">{app.internship.company.name}</p>
        </td>
        <td role="cell" data-label="Applied" className="px-4 py-3 whitespace-nowrap">{formatDate(app.applied_at)}</td>
        <td role="cell" data-label="Status" className="px-4 py-3"><StatusBadge status={app.status} /></td>
        <td role="cell" className="px-4 py-3 whitespace-nowrap md:text-right">
          <button type="button" className="btn-link mr-4" aria-expanded={open} onClick={onToggle}>History</button>
          {WITHDRAWABLE.includes(app.status) && <button type="button" className="btn-secondary py-1" onClick={onWithdraw}>Withdraw</button>}
        </td>
      </tr>
      {open && (
        <tr role="row" className="bg-slate-50">
          <td role="cell" colSpan={4} className="px-4 py-3">
            <div className="grow-in"><ol className="flex flex-wrap items-center gap-2 text-sm" aria-label={`Status history for ${app.internship.title}`}>
              {app.history.map((h, k) => (
                <li key={k} className="flex items-center gap-2">
                  {k > 0 && <span aria-hidden="true">→</span>}
                  <span>{label(h.to_status)} <span className="text-slate-500">{formatDate(h.changed_at)}</span>{h.note ? ` — “${h.note}”` : ''}</span>
                </li>
              ))}
            </ol></div>
          </td>
        </tr>
      )}
    </>
  )
}
