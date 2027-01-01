/**
 * Reads the search page's filters from the URL. A value the API would refuse (a hand-edited or old link)
 * is dropped, so the page still shows results.
 */
const wholeNumber = (v) => /^\d{1,9}$/.test(v)

const VALID = {
  q: (v) => v.length <= 100,
  category_id: wholeNumber,
  city_id: wholeNumber,
  skill_id: wholeNumber,
  min_stipend: wholeNumber,
  max_duration: (v) => wholeNumber(v) && Number(v) >= 1 && Number(v) <= 12,
  work_mode: (v) => ['onsite', 'remote', 'hybrid'].includes(v),
  eligible_only: (v) => v === 'true',
  sort: (v) => ['newest', 'deadline', 'stipend'].includes(v),
}

/** The usable filters, as API query parameters. */
export function searchQuery(params) {
  const query = {}
  for (const [name, valid] of Object.entries(VALID)) {
    const value = params.get(name)
    if (value && valid(value)) query[name] = value
  }
  return query
}

/** The page number from the URL; anything that is not a positive whole number means page 1. */
export function searchPage(params) {
  const value = params.get('page') || ''
  return wholeNumber(value) && Number(value) > 0 ? Number(value) : 1
}
