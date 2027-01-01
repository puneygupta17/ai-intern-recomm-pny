/**
 * Finds the headings in a posting's description. Descriptions are stored as plain text, so a heading is
 * recognised by its wording: a short line that ends with a colon, or one that starts like a usual section title.
 */
const MAX_HEADING_CHARS = 70

// Titles that may go on ("About Paytm", "What you'll do", "Benefits of joining us")
const OPENING = new RegExp(
  '^(about|who (we|you|can|should|are)|who[\'’]re|(what|what[\'’]s|why)|'
  + 'how (to apply|we work|you)|where you|(key|core|main|primary|job|role|your|day-to-day) (responsibilities|requirements|skills|duties)|'
  + '(roles|duties) (and|&) responsibilities|(experience|salary|compensation) (and|&) (qualifications|benefits)|responsibilities|requirements|qualifications|(minimum|basic|essential|required|preferred|desired|additional|mandatory|educational) '
  + '(requirements?|qualifications?|skills?|experience|eligibility)|eligibility( criteria)?$|benefits|perks|'
  + 'nice[- ]to[- ]haves?|good[- ]to[- ]have|must[- ]haves?|bonus points|'
  + '(job|role|position|company|internship|program(me)?) (description|overview|summary|details|highlights|purpose)|'
  + '(our|the) (mission|vision|values|story|culture|team|role|job|opportunity|company|impact)$|life at|(the )?ideal candidate|'
  + 'skills (&|and|you|needed|required)|(our )?interview process|(selection|hiring|application) process|equal opportunity|'
  + 'you (will|have|are|bring|might|may)$|you[\'’]ll (do|need|bring|learn|have)$|in this role$)(?![\\w-])', 'i')

// Single words are headings only when they are the whole line
const WHOLE = /^(overview|role|summary|skills|experience|education|location|duration|stipend|compensation|salary|details|highlights|key highlights|preferred|required|mandatory|essential|desirable|desired|expectations|disclaimer|important note|note|achievements|your background|your role|vision & mission|good-to-have\(s\))$/i

export function isHeading(line) {
  const text = line.trim()
  if (!text || text.length > MAX_HEADING_CHARS) return false
  // Without the emoji, "#" or "**" before the words, and the ":" or "-" after them
  const words = text.replace(/^[^A-Za-z0-9]+/, '').replace(/[\s:*?–-]+$/, '')
  if (!words || /[.,;!]$/.test(words) || /:\s/.test(words) || /https?:|www\./i.test(words)) return false
  if (/:\**$/.test(text)) return true
  return !/^[-•●*]\s/.test(text) && words.split(/\s+/).length <= 8 && (OPENING.test(words) || WHOLE.test(words))
}

/** The description cut into pieces, in order: [{ text, heading }]. Joining the texts gives the description back. */
export function descriptionParts(description) {
  const parts = []
  for (const line of (description ?? '').match(/.*\n|.+$/g) ?? []) {
    const heading = isHeading(line)
    const last = parts.at(-1)
    if (last && last.heading === heading) last.text += line
    else parts.push({ text: line, heading })
  }
  return parts
}
