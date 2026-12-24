/** FR-S-05: interests, preferred cities, work mode, minimum stipend, duration, earliest start. */
import { useState } from 'react'

import api from '../../../api/client.js'
import Alert from '../../../components/Alert.jsx'
import CheckboxGroup from '../../../components/CheckboxGroup.jsx'
import FieldErrors from '../../../components/FieldErrors.jsx'
import { label } from '../../../utils/format.js'

export default function PreferencesSection({ profile, options, onSaved }) {
  const [form, setForm] = useState({
    interest_category_ids: profile.interests.map((c) => c.id),
    preferred_city_ids: profile.preferred_cities.map((c) => c.id),
    work_mode: profile.work_mode,
    min_stipend: profile.min_stipend ?? '',
    preferred_duration_months: profile.preferred_duration_months ?? '',
    available_from: profile.available_from ?? '',
  })
  const [error, setError] = useState(null)
  const [saved, setSavedFlag] = useState(false)
  const [busy, setBusy] = useState(false)
  const update = (patch) => {
    setSavedFlag(false)
    setForm((f) => ({ ...f, ...patch }))
  }

  async function onSubmit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const { data } = await api.put('/students/me/preferences', {
        ...form,
        min_stipend: form.min_stipend === '' ? null : Number(form.min_stipend),
        preferred_duration_months: form.preferred_duration_months === '' ? null : Number(form.preferred_duration_months),
        available_from: form.available_from || null,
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
    <section className="card" aria-labelledby="preferences">
      <h2 id="preferences" className="section-title mb-1">Interests and preferences</h2>
      <p className="mb-4 text-sm text-slate-600">
        Your preferred cities, work mode, stipend and duration affect how recommendations are ranked.
      </p>
      <form onSubmit={onSubmit} className="space-y-5" noValidate>
        <CheckboxGroup legend="Interests" options={options.categories} value={form.interest_category_ids}
          onChange={(v) => update({ interest_category_ids: v })} />
        <CheckboxGroup legend="Preferred cities" hint="Remote internships always count as a location match."
          options={options.cities.map((c) => ({ id: c.id, name: c.name }))} value={form.preferred_city_ids}
          onChange={(v) => update({ preferred_city_ids: v })} columns="sm:grid-cols-4" />
        <fieldset>
          <legend className="label">Work mode</legend>
          <div className="grid grid-cols-2 gap-x-4 sm:flex sm:flex-wrap sm:gap-5">
            {['any', 'remote', 'onsite', 'hybrid'].map((m) => (
              <label key={m} className="flex items-center gap-2 text-sm pointer-coarse:min-h-11">
                <input type="radio" name="work_mode" className="shrink-0 accent-indigo-600" checked={form.work_mode === m} onChange={() => update({ work_mode: m })} />
                {label(m)}
              </label>
            ))}
          </div>
        </fieldset>
        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label htmlFor="min_stipend" className="label">Minimum stipend (₹/month)</label>
            <input id="min_stipend" type="number" min={0} step={1000} className="input" value={form.min_stipend} onChange={(e) => update({ min_stipend: e.target.value })} />
          </div>
          <div>
            <label htmlFor="duration" className="label">Preferred duration</label>
            <select id="duration" className="input" value={form.preferred_duration_months} onChange={(e) => update({ preferred_duration_months: e.target.value })}>
              <option value="">No preference</option>
              {Array.from({ length: 12 }, (_, k) => k + 1).map((m) => <option key={m} value={m}>{m} month{m > 1 ? 's' : ''}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="available_from" className="label">Available from</label>
            <input id="available_from" type="date" className="input" value={form.available_from} onChange={(e) => update({ available_from: e.target.value })} />
          </div>
        </div>
        <FieldErrors error={error} />
        {saved && <Alert kind="success">Preferences saved.</Alert>}
        <div className="flex justify-end">
          <button type="submit" className="btn-primary" disabled={busy}>{busy ? 'Saving…' : 'Save preferences'}</button>
        </div>
      </form>
    </section>
  )
}
