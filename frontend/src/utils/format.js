/** Display helpers. Money is integer rupees per month; dates are YYYY-MM-DD or ISO strings from the API. */

import { isImported } from './sources.js'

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

/**
 * "Pune", "Pune (hybrid)", "Remote (India)". An imported posting with no matching city shows its own location text.
 * A remote import shows that text too, so "India" is never claimed for a posting that does not say it.
 */
export function location(internship) {
  const { work_mode: mode, city, location_text: text } = internship
  if (mode === 'remote') {
    if (!text) return isImported(internship.source) ? 'Remote' : 'Remote (India)' // recruiters post remote within India only
    return /remote/i.test(text) ? text : `Remote (${text})`
  }
  const place = city?.name || text || 'Location not listed'
  return mode === 'hybrid' && !/hybrid/i.test(place) ? `${place} (hybrid)` : place
}

/** The company's own location text when `location` shows only our city name for it (it may name more cities). */
export function listedLocation({ work_mode: mode, city, location_text: text }) {
  if (mode === 'remote' || !city || !text) return null
  return text.trim().toLowerCase() === city.name.toLowerCase() ? null : text
}

export function percent(value) {
  return `${Math.round((value || 0) * 100)}%`
}
