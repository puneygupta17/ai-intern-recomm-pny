/** FR-S-03: institution, degree, branch, year, graduation year, CGPA (0–10, two decimals). */
import { useState } from 'react'

import api from '../../../api/client.js'
import Alert from '../../../components/Alert.jsx'
import FieldErrors from '../../../components/FieldErrors.jsx'

export default function EducationSection({ profile, options, onSaved }) {
  const [form, setForm] = useState({
    institution: profile.institution || '',
    degree_id: profile.degree?.id ?? '',
    branch_id: profile.branch?.id ?? '',
    year_of_study: profile.year_of_study ?? '',
    graduation_year: profile.graduation_year ?? '',
    cgpa: profile.cgpa ?? '',
  })
  const [error, setError] = useState(null)
  const [saved, setSavedFlag] = useState(false)
  const [busy, setBusy] = useState(false)
  const set = (field) => (e) => {
    setSavedFlag(false)
    setForm((f) => ({ ...f, [field]: e.target.value }))
  }
  const cgpaInvalid = form.cgpa !== '' && (Number(form.cgpa) < 0 || Number(form.cgpa) > 10)
  const numberOrNull = (v) => (v === '' ? null : Number(v))

  async function onSubmit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const { data } = await api.put('/students/me/profile', {
        institution: form.institution.trim() || null,
        degree_id: numberOrNull(form.degree_id),
        branch_id: numberOrNull(form.branch_id),
        year_of_study: numberOrNull(form.year_of_study),
        graduation_year: numberOrNull(form.graduation_year),
        cgpa: numberOrNull(form.cgpa),
      })
      onSaved(data)
      setSavedFlag(true)
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card" aria-labelledby="education">
      <h2 id="education" className="section-title mb-4">Education</h2>
      <form onSubmit={onSubmit} className="grid gap-4 sm:grid-cols-3" noValidate>
        <div className="sm:col-span-3">
          <label htmlFor="institution" className="label">Institution</label>
          <input id="institution" className="input" maxLength={150} value={form.institution} onChange={set('institution')} />
        </div>
        <div>
          <label htmlFor="degree" className="label">Degree</label>
          <select id="degree" className="input" value={form.degree_id} onChange={set('degree_id')}>
            <option value="">Select…</option>
            {options.degrees.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="branch" className="label">Branch</label>
          <select id="branch" className="input" value={form.branch_id} onChange={set('branch_id')}>
            <option value="">Select…</option>
            {options.branches.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="year" className="label">Year of study</label>
          <select id="year" className="input" value={form.year_of_study} onChange={set('year_of_study')}>
            <option value="">Select…</option>
            {[1, 2, 3, 4, 5].map((y) => <option key={y} value={y}>Year {y}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="graduation" className="label">Graduation year</label>
          <input id="graduation" type="number" min={2000} max={2100} className="input" value={form.graduation_year} onChange={set('graduation_year')} />
        </div>
        <div>
          <label htmlFor="cgpa" className="label">CGPA (out of 10)</label>
          <input
            id="cgpa" type="number" step="0.01" min={0} max={10} className="input" value={form.cgpa}
            onChange={set('cgpa')} aria-invalid={cgpaInvalid} aria-describedby="cgpa-hint"
          />
          <p id="cgpa-hint" className={`mt-1 text-xs ${cgpaInvalid ? 'text-red-700' : 'text-slate-500'}`}>Between 0.00 and 10.00.</p>
        </div>
        <div className="flex items-end justify-end sm:col-span-1">
          <button type="submit" className="btn-primary" disabled={busy || cgpaInvalid}>{busy ? 'Saving…' : 'Save education'}</button>
        </div>
        <div className="max-lg:empty:hidden sm:col-span-3">
          <FieldErrors error={error} />
          {saved && <Alert kind="success">Education saved.</Alert>}
        </div>
      </form>
    </section>
  )
}
