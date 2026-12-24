/** The posting form itself (FR-R-04, FR-R-05). `posting` is null when creating. */
import { useState } from 'react'
import { Link, useNavigate } from 'react-router'

import api from '../../api/client.js'
import Alert from '../../components/Alert.jsx'
import CheckboxGroup from '../../components/CheckboxGroup.jsx'
import FieldErrors from '../../components/FieldErrors.jsx'
import SkillPicker from '../../components/SkillPicker.jsx'
import { label } from '../../utils/format.js'
import { EMPTY_POSTING, fromPosting, todayIso, toPayload, validatePosting } from '../../utils/posting.js'

export default function PostingEditor({ options, posting }) {
  const editing = posting != null
  const id = posting?.id
  const navigate = useNavigate()
  const [form, setForm] = useState(() => (posting ? fromPosting(posting) : EMPTY_POSTING))
  const [problems, setProblems] = useState([])
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (field) => (e) => setForm((f) => ({ ...f, [field]: e.target.value }))
  const takenIds = [...form.required, ...form.preferred].map((s) => s.id)

  async function onSubmit(event) {
    event.preventDefault()
    const found = validatePosting(form, editing && form.deadline === posting.deadline ? null : todayIso())
    setProblems(found)
    if (found.length) return
    setBusy(true)
    setError(null)
    try {
      if (editing) await api.patch(`/recruiter/internships/${id}`, toPayload(form))
      else await api.post('/recruiter/internships', toPayload(form))
      navigate('/recruiter')
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div>
        <h1 className="page-title">{editing ? 'Edit internship' : 'New internship'}</h1>
        <p className="text-sm text-slate-600">The internship must be in an Indian city, or remote within India.</p>
      </div>
      {posting?.status === 'rejected' && (
        <Alert kind="warning">Rejected: {posting.rejection_reason}. Saving your changes sends it for approval again.</Alert>
      )}
      {posting?.status === 'open' && <Alert kind="info">This posting is open: your changes go live as soon as you save.</Alert>}
      {!editing && <Alert kind="info">New postings are reviewed by an admin before students can see them.</Alert>}

      <form onSubmit={onSubmit} className="card space-y-5" noValidate>
        <div>
          <label htmlFor="title" className="label">Title</label>
          <input id="title" className="input" maxLength={150} value={form.title} onChange={set('title')} />
        </div>
        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label htmlFor="category" className="label">Category</label>
            <select id="category" className="input" value={form.category_id} onChange={set('category_id')}>
              <option value="">Select…</option>
              {options.categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="work_mode" className="label">Work mode</label>
            <select id="work_mode" className="input" value={form.work_mode} onChange={set('work_mode')}>
              {options.work_modes.map((m) => <option key={m} value={m}>{m === 'remote' ? 'Remote (within India)' : label(m)}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="city" className="label">City{form.work_mode === 'remote' ? ' (optional)' : ''}</label>
            <select id="city" className="input" value={form.city_id} onChange={set('city_id')}>
              <option value="">{form.work_mode === 'remote' ? 'None' : 'Select…'}</option>
              {options.cities.map((c) => <option key={c.id} value={c.id}>{c.name}, {c.state}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="stipend" className="label">Stipend (₹ per month)</label>
            <input id="stipend" type="number" min={0} step={500} className="input" value={form.stipend_monthly} onChange={set('stipend_monthly')} />
          </div>
          <div>
            <label htmlFor="duration" className="label">Duration</label>
            <select id="duration" className="input" value={form.duration_months} onChange={set('duration_months')}>
              {Array.from({ length: 12 }, (_, k) => k + 1).map((m) => <option key={m} value={m}>{m} month{m > 1 ? 's' : ''}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="openings" className="label">Openings</label>
            <input id="openings" type="number" min={1} max={1000} className="input" value={form.openings} onChange={set('openings')} />
          </div>
          <div>
            <label htmlFor="start" className="label">Start date</label>
            <input id="start" type="date" className="input" value={form.start_date} onChange={set('start_date')} />
          </div>
          <div>
            <label htmlFor="deadline" className="label">Application deadline</label>
            <input id="deadline" type="date" className="input" value={form.deadline} onChange={set('deadline')} />
          </div>
          <div>
            <label htmlFor="min_cgpa" className="label">Minimum CGPA (optional)</label>
            <input id="min_cgpa" type="number" min={0} max={10} step="0.01" className="input" value={form.min_cgpa} onChange={set('min_cgpa')} />
          </div>
        </div>
        <div>
          <label htmlFor="description" className="label">Description</label>
          <textarea id="description" className="input" rows={6} maxLength={5000} value={form.description} onChange={set('description')}
            aria-describedby="desc-count" />
          <p id="desc-count" className="mt-1 text-xs text-slate-500">{form.description.trim().length}/5000 (at least 50)</p>
        </div>
        <SkillPicker label="Required skills (at least one)" selected={form.required} exclude={takenIds}
          onAdd={(s) => setForm((f) => ({ ...f, required: [...f.required, s] }))}
          onRemove={(s) => setForm((f) => ({ ...f, required: f.required.filter((x) => x.id !== s.id) }))} />
        <SkillPicker label="Preferred skills (optional)" selected={form.preferred} exclude={takenIds}
          onAdd={(s) => setForm((f) => ({ ...f, preferred: [...f.preferred, s] }))}
          onRemove={(s) => setForm((f) => ({ ...f, preferred: f.preferred.filter((x) => x.id !== s.id) }))} />

        <fieldset className="space-y-4 border-t border-slate-200 pt-4">
          <legend className="section-title">Eligibility</legend>
          <p className="text-sm text-slate-600">Leave a group empty to accept everyone.</p>
          <CheckboxGroup legend="Degrees" options={options.degrees} value={form.eligible_degree_ids}
            onChange={(v) => setForm((f) => ({ ...f, eligible_degree_ids: v }))} />
          <CheckboxGroup legend="Branches" options={options.branches} value={form.eligible_branch_ids}
            onChange={(v) => setForm((f) => ({ ...f, eligible_branch_ids: v }))} />
          <CheckboxGroup legend="Years of study" options={[1, 2, 3, 4, 5].map((y) => ({ id: y, name: `Year ${y}` }))}
            value={form.eligible_years} onChange={(v) => setForm((f) => ({ ...f, eligible_years: v.sort() }))} columns="sm:grid-cols-5" />
        </fieldset>

        {problems.length > 0 && (
          <div role="alert" className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-900">
            <p className="font-medium">Please fix these first:</p>
            <ul className="mt-1 list-disc pl-5">{problems.map((p) => <li key={p}>{p}</li>)}</ul>
          </div>
        )}
        <FieldErrors error={error} />
        <div className="flex justify-end gap-2">
          <Link to="/recruiter" className="btn-secondary">Cancel</Link>
          <button type="submit" className="btn-primary" disabled={busy}>
            {busy ? 'Saving…' : editing ? (posting.status === 'rejected' ? 'Resubmit for approval' : 'Save changes') : 'Submit for approval'}
          </button>
        </div>
      </form>
    </div>
  )
}
