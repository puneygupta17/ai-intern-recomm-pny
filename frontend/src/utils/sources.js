/**
 * Where a posting comes from. An imported posting is applied to on another website, and we store no real stipend, duration or
 * deadline for it (the database holds placeholders). Keep the keys equal to backend/app/ingest/sources.py.
 */
const IMPORT_SOURCES = {
  greenhouse: { name: 'Greenhouse' }, // hosts companies' own job boards
  lever: { name: 'Lever' }, // hosts companies' own job boards
  ashby: { name: 'Ashby' }, // hosts companies' own job boards
  workable: { name: 'Workable' }, // hosts companies' own job boards
  recruitee: { name: 'Recruitee' }, // hosts companies' own job boards
  // A separate job board. Its API terms ask for a visible link to it wherever its listings are shown.
  himalayas: { name: 'Himalayas', boardUrl: 'https://himalayas.app' },
}

export function isImported(source) {
  return Object.hasOwn(IMPORT_SOURCES, source ?? '')
}

/** "Himalayas", or null for a posting made on this site. */
export function sourceName(source) {
  return isImported(source) ? IMPORT_SOURCES[source].name : null
}

/** The job board to credit with a link, or null when the listing is the company's own. */
export function boardUrl(source) {
  return isImported(source) ? IMPORT_SOURCES[source].boardUrl ?? null : null
}
