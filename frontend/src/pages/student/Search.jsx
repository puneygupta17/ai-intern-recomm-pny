/** Wireframe §8.8 (FR-S-11). Filters live in the URL, so Back and shared links keep them. */
import { useState } from 'react'
import { useSearchParams } from 'react-router'

import api from '../../api/client.js'
import Alert from '../../components/Alert.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import ListingCard from '../../components/ListingCard.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import Pagination from '../../components/Pagination.jsx'
import SkillPicker from '../../components/SkillPicker.jsx'
import { useApi } from '../../hooks/useApi.js'
import { useMetaOptions } from '../../hooks/useMetaOptions.js'
import { label } from '../../utils/format.js'
import { setSaved } from '../../utils/internships.js'

const FILTERS = ['q', 'category_id', 'city_id', 'work_mode', 'min_stipend', 'max_duration', 'skill_id', 'eligible_only', 'sort']
const NOT_IN_PANEL = ['q', 'sort'] // these two have their own controls on the page

export default function Search() {
  const [params, setParams] = useSearchParams()
  const options = useMetaOptions()
  const [draft, setDraft] = useState(params.get('q') || '')
  const [skill, setSkill] = useState(null)
  const [filtersOpen, setFiltersOpen] = useState(false) // only matters below 1024 px; the panel always shows above
  const [actionError, setActionError] = useState(null)
  const query = Object.fromEntries(FILTERS.filter((k) => params.get(k)).map((k) => [k, params.get(k)]))
  const activeFilters = Object.keys(query).filter((k) => !NOT_IN_PANEL.includes(k)).length
  const page = Number(params.get('page') || 1)
  const key = params.toString()

  const { data, error, loading, reload, setData } = useApi(
    (signal) => api.get('/internships', { params: { ...query, page, size: 10 }, signal }).then((r) => r.data),
    [key],
  )

  function setFilter(name, value) {
    const next = new URLSearchParams(params)
    if (value === '' || value == null || value === false) next.delete(name)
    else next.set(name, value)
    next.delete('page')
    setParams(next)
  }

  async function onToggleSave(listing) {
    setActionError(null)
    try {
      await setSaved(listing.id, !listing.saved, 'search')
      setData((d) => ({ ...d, items: d.items.map((x) => (x.id === listing.id ? { ...x, saved: !x.saved } : x)) }))
    } catch (err) {
      setActionError(err)
    }
  }

  const opts = options.data
  return (
    <div className="space-y-4">
      <div>
        <h1 className="page-title">Search internships</h1>
        <p className="text-sm text-slate-600">Internships in India only.</p>
      </div>
      <form role="search" className="flex gap-2" onSubmit={(e) => { e.preventDefault(); setFilter('q', draft.trim()) }}>
        <label htmlFor="q" className="sr-only">Search title, description or company</label>
        <input id="q" className="input text-ellipsis" placeholder="Search title, description or company…" value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={100} />
        <button type="submit" className="btn-primary">Search</button>
      </form>

      <div className="grid gap-6 lg:grid-cols-[16rem_1fr]">
        <aside aria-label="Filters">
          <button type="button" className="btn-secondary w-full lg:hidden" aria-expanded={filtersOpen} aria-controls="filter-panel"
            onClick={() => setFiltersOpen(!filtersOpen)}>
            Filters{activeFilters > 0 && ` (${activeFilters} active)`} <span aria-hidden="true" className="text-xl leading-none">{filtersOpen ? '▴' : '▾'}</span>
          </button>
          <div id="filter-panel" className={`card h-fit space-y-4 max-lg:mt-3 ${filtersOpen ? '' : 'max-lg:hidden'}`}>
            <h2 className="font-semibold max-lg:hidden">Filters</h2>
            {opts && (
              <>
                <div>
                  <label htmlFor="f-category" className="label">Category</label>
                  <select id="f-category" className="input" value={params.get('category_id') || ''} onChange={(e) => setFilter('category_id', e.target.value)}>
                    <option value="">Any</option>
                    {opts.categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                  </select>
                </div>
                <div>
                  <label htmlFor="f-city" className="label">City</label>
                  <select id="f-city" className="input" value={params.get('city_id') || ''} aria-describedby={params.get('city_id') ? 'city-note' : undefined} onChange={(e) => setFilter('city_id', e.target.value)}>
                    <option value="">Any</option>
                    {opts.cities.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                  </select>
                  {params.get('city_id') && (
                    <p id="city-note" className="mt-1 text-xs text-slate-500">
                      Leaves out internships with no city listed, such as some remote ones. One in several cities is
                      found only under the first.
                    </p>
                  )}
                </div>
                <div>
                  <label htmlFor="f-mode" className="label">Work mode</label>
                  <select id="f-mode" className="input" value={params.get('work_mode') || ''} onChange={(e) => setFilter('work_mode', e.target.value)}>
                    <option value="">Any</option>
                    {opts.work_modes.map((m) => <option key={m} value={m}>{label(m)}</option>)}
                  </select>
                </div>
              </>
            )}
            <div>
              <label htmlFor="f-stipend" className="label">Stipend at least (₹)</label>
              {/* The key resets the box when the filter is cleared */}
              <input key={params.get('min_stipend')} id="f-stipend" type="number" min={0} step={1000} className="input" defaultValue={params.get('min_stipend') || ''}
                onBlur={(e) => setFilter('min_stipend', e.target.value)} />
            </div>
            <div>
              <label htmlFor="f-duration" className="label">Duration at most</label>
              <select id="f-duration" className="input" value={params.get('max_duration') || ''} onChange={(e) => setFilter('max_duration', e.target.value)}>
                <option value="">Any</option>
                {[1, 2, 3, 4, 6, 9, 12].map((m) => <option key={m} value={m}>{m} month{m > 1 ? 's' : ''}</option>)}
              </select>
            </div>
            <p className="text-xs text-slate-500">
              We don’t have stipend or duration for imported postings, so these two filters always include them.
            </p>
            <SkillPicker label="Requires skill" selected={skill ? [skill] : []}
              onAdd={(s) => { setSkill(s); setFilter('skill_id', s.id) }}
              onRemove={() => { setSkill(null); setFilter('skill_id', '') }} />
            <label className="flex items-center gap-2 text-sm pointer-coarse:min-h-11">
              <input type="checkbox" className="h-4 w-4 shrink-0 accent-indigo-600" checked={params.get('eligible_only') === 'true'}
                onChange={(e) => setFilter('eligible_only', e.target.checked ? 'true' : '')} />
              Only internships I'm eligible for
            </label>
            <button type="button" className="btn-secondary w-full" onClick={() => { setDraft(''); setSkill(null); setParams({}) }}>
              Clear filters
            </button>
          </div>
        </aside>

        <section aria-labelledby="results" aria-busy={loading}>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h2 id="results" className="text-sm text-slate-600" aria-live="polite">
              {data ? `${data.total} result${data.total === 1 ? '' : 's'}` : ' '}
            </h2>
            <div className="flex items-center gap-2">
              <label htmlFor="sort" className="text-sm text-slate-600">Sort</label>
              <select id="sort" className="input w-40 py-1" value={params.get('sort') || 'newest'} onChange={(e) => setFilter('sort', e.target.value)}>
                <option value="newest">Newest</option>
                <option value="deadline">Deadline soonest</option>
                <option value="stipend">Highest stipend</option>
              </select>
            </div>
          </div>
          {actionError && <div className="mb-3"><Alert kind="error">{actionError.message}</Alert></div>}
          {loading && !data && <LoadingState />}
          {error && <ErrorState error={error} onRetry={reload} />}
          {data && !error && (data.items.length === 0 ? (
            <EmptyState title="No internships match these filters" message="Try removing a filter or searching for something broader." />
          ) : (
            <>
              <ul className="space-y-3">
                {data.items.map((l) => (
                  <li key={l.id}><ListingCard listing={l} source="search" onToggleSave={onToggleSave} /></li>
                ))}
              </ul>
              <Pagination page={data.page} size={data.size} total={data.total}
                onChange={(p) => { const next = new URLSearchParams(params); next.set('page', p); setParams(next) }} />
            </>
          ))}
        </section>
      </div>
    </div>
  )
}
