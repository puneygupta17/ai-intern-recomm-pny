/** Display helpers. Money is integer rupees per month; dates are YYYY-MM-DD or ISO strings from the API. */

const rupees = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 })

export function money(amount) {
  return amount == null ? '—' : rupees.format(amount)
}

export function formatDate(value) {
  if (!value) return '—'
  // A bare date is a calendar day: parse it as local midnight, not UTC, so it never shifts by a day.
  const date = /^\d{4}-\d{2}-\d{2}$/.test(value) ? new Date(`${value}T00:00:00`) : new Date(value)
  return date.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
}

export function months(n) {
  return n === 1 ? '1 month' : `${n} months`
}

const LABELS = {
  onsite: 'On-site', remote: 'Remote', hybrid: 'Hybrid', any: 'Any',
  applied: 'Applied', under_review: 'Under review', shortlisted: 'Shortlisted', selected: 'Selected',
  rejected: 'Rejected', withdrawn: 'Withdrawn', pending_approval: 'Pending approval', open: 'Open',
  closed: 'Closed', pending: 'Pending', approved: 'Approved',
  semantic: 'Profile similarity', skill: 'Skill match', preference: 'Preferences', collaborative: 'Similar students',
}

export function label(value) {
  return LABELS[value] || value
}

export function location(internship) {
  if (internship.work_mode === 'remote') return 'Remote'
  const city = internship.city?.name || internship.location_text || ''
  return internship.work_mode === 'hybrid' ? `${city} (hybrid)` : city
}

export function percent(value) {
  return `${Math.round((value || 0) * 100)}%`
}
