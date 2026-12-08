import { label } from '../utils/format.js'

const COLOURS = {
  applied: 'bg-sky-100 text-sky-800', under_review: 'bg-indigo-100 text-indigo-800',
  shortlisted: 'bg-violet-100 text-violet-800', selected: 'bg-green-100 text-green-800',
  rejected: 'bg-red-100 text-red-800', withdrawn: 'bg-slate-200 text-slate-700',
  open: 'bg-green-100 text-green-800', pending_approval: 'bg-amber-100 text-amber-900',
  pending: 'bg-amber-100 text-amber-900', approved: 'bg-green-100 text-green-800', closed: 'bg-slate-200 text-slate-700',
  expired: 'bg-slate-200 text-slate-700',
}

/** The status is written out in words; colour only supports it (NFR-16). */
export default function StatusBadge({ status }) {
  return (
    <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-medium ${COLOURS[status] || 'bg-slate-100'}`}>
      {status === 'expired' ? 'Expired' : label(status)}
    </span>
  )
}
