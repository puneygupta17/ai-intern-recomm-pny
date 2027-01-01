/** Forgiving search: finds the word a student probably meant. The server only finds text that is spelled the same. */

/** How many letters must be added, removed, changed or swapped with their neighbour to turn `a` into `b`. */
export function distance(a, b) {
  const rows = [Array.from({ length: b.length + 1 }, (_, n) => n)]
  for (let i = 1; i <= a.length; i += 1) {
    rows[i] = [i]
    for (let j = 1; j <= b.length; j += 1) {
      const change = a[i - 1] === b[j - 1] ? 0 : 1
      rows[i][j] = Math.min(rows[i - 1][j] + 1, rows[i][j - 1] + 1, rows[i - 1][j - 1] + change)
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) rows[i][j] = Math.min(rows[i][j], rows[i - 2][j - 2] + 1)
    }
  }
  return rows[a.length][b.length]
}

/** One wrong letter in a word of 4 or 5, two in a longer one. Shorter words are too easily mistaken for others. */
const allowed = (word) => (word.length < 4 ? 0 : word.length < 6 ? 1 : 2)

function closest(word, known) {
  let best = null
  let least = allowed(word) + 1
  for (const other of known) {
    if (Math.abs(other.length - word.length) >= least) continue
    const d = distance(word, other)
    if (d < least) [best, least] = [other, d]
  }
  return best
}

const split = (text) => text.toLowerCase().split(/[\s,/()&]+/).filter(Boolean)

/** Up to three other searches to offer when `query` found nothing. `names` are known skills, fields and cities. */
export function suggestions(query, names) {
  const known = new Set(names.flatMap(split))
  const typed = split(query)
  const fixed = typed.map((word) => (known.has(word) ? word : closest(word, known) ?? word))
  const whole = fixed.join(' ')
  // Words that stand apart in a posting are not found as one phrase, so each is offered on its own too.
  const single = fixed.length > 1 ? fixed.filter((word) => word.length > 3) : []
  return [...new Set([whole, ...single])].filter((text) => text !== query.trim().toLowerCase()).slice(0, 3)
}

/** Options whose label contains the text; if none does, those with a word spelled nearly like it. */
export function matching(options, text) {
  const q = text.trim().toLowerCase()
  if (!q) return options
  const found = options.filter((o) => o.label.toLowerCase().includes(q))
  return found.length ? found : options.filter((o) => split(o.label).some((word) => closest(q, [word])))
}
