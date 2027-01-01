/** FR-A-05: the skill dictionary: search, add, aliases, deactivate, merge. */
import { useState } from 'react'

import api from '../../api/client.js'
import Alert from '../../components/Alert.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import FieldErrors from '../../components/FieldErrors.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import Pagination from '../../components/Pagination.jsx'
import SkillAdminRow from '../../components/SkillAdminRow.jsx'
import { useSingleFlight } from '../../components/useSingleFlight.js'
import { useApi } from '../../hooks/useApi.js'

const TYPES = ['language', 'framework', 'library', 'tool', 'platform', 'concept', 'soft']
const EMPTY = { name: '', skill_type: 'tool', aliases: '', case_sensitive: false }

export default function SkillsTab() {
  const [q, setQ] = useState('')
  const [draft, setDraft] = useState('')
  const [page, setPage] = useState(1)
  const [actionError, setActionError] = useState(null)
  const [form, setForm] = useState(EMPTY)
  const [createError, setCreateError] = useState(null)
  const [created, setCreated] = useState(null)
  const { data, error, loading, reload } = useApi(
    (signal) => api.get('/admin/skills', { params: { q: q || undefined, page, size: 15 }, signal }).then((r) => r.data), [q, page])

  const [creating, once] = useSingleFlight()

  function create(event) {
    event.preventDefault()
    once(async () => {
      setCreateError(null)
      setCreated(null)
      try {
        const aliases = form.aliases.split(',').map((a) => a.trim()).filter(Boolean)
        const { data: skill } = await api.post('/admin/skills',
          { name: form.name.trim(), skill_type: form.skill_type, aliases, case_sensitive: form.case_sensitive })
        setCreated(skill.name)
        setForm(EMPTY)
        reload()
      } catch (err) {
        setCreateError(err)
      }
    })
  }

  return (
    <section className="space-y-4" aria-label="Skills">
      <form onSubmit={create} className="card grid gap-3 sm:grid-cols-[1fr_10rem_1fr_auto] sm:items-end">
        <div>
          <label htmlFor="new-skill" className="label">New skill</label>
          <input id="new-skill" className="input" maxLength={80} value={form.name} onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))} />
        </div>
        <div>
          <label htmlFor="new-type" className="label">Type</label>
          <select id="new-type" className="input" value={form.skill_type} onChange={(e) => setForm((f) => ({ ...f, skill_type: e.target.value }))}>
            {TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="new-aliases" className="label">Aliases (comma-separated)</label>
          <input id="new-aliases" className="input" value={form.aliases} onChange={(e) => setForm((f) => ({ ...f, aliases: e.target.value }))} />
        </div>
        <button type="submit" className="btn-primary" disabled={creating || !form.name.trim()}>Add skill</button>
        <label className="flex items-center gap-2 text-sm pointer-coarse:min-h-11 sm:col-span-4">
          <input type="checkbox" className="h-4 w-4 shrink-0 accent-indigo-600" checked={form.case_sensitive}
            onChange={(e) => setForm((f) => ({ ...f, case_sensitive: e.target.checked }))} />
          Case-sensitive: find it in resumes only with these capitals (for names like Go or R)
        </label>
        <div className="sm:col-span-4">
          <FieldErrors error={createError} />
          <Alert kind="success">{created && `Added “${created}”.`}</Alert>
        </div>
      </form>

      <form role="search" className="flex gap-2" onSubmit={(e) => { e.preventDefault(); setQ(draft.trim()); setPage(1) }}>
        <label htmlFor="skill-q" className="sr-only">Search skills or aliases</label>
        <input id="skill-q" className="input" placeholder="Search skills or aliases…" value={draft} onChange={(e) => setDraft(e.target.value)} />
        <button type="submit" className="btn-secondary">Search</button>
      </form>
      {actionError && <Alert kind="error">{actionError.message}</Alert>}
      {loading && !data && <LoadingState variant="rows" />}
      {error && <ErrorState error={error} onRetry={reload} />}
      {data && (data.total === 0 ? <EmptyState title="No skills match" /> : (
        <>
          <p className="text-sm text-slate-600">{data.total} skills</p>
          <ul className="space-y-2">
            {data.items.map((s) => <SkillAdminRow key={s.id} skill={s} onChanged={reload} onError={setActionError} />)}
          </ul>
          <Pagination page={data.page} size={data.size} total={data.total} onChange={setPage} />
        </>
      ))}
    </section>
  )
}
