/** FR-S-04: add or remove dictionary skills (aliases resolve to the canonical name), with optional proficiency. */
import { useState } from 'react'

import api from '../../../api/client.js'
import Alert from '../../../components/Alert.jsx'
import FieldErrors from '../../../components/FieldErrors.jsx'
import SkillPicker from '../../../components/SkillPicker.jsx'

export default function SkillsSection({ profile, onSaved }) {
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const skills = profile.skills.map((s) => ({ ...s.skill, proficiency: s.proficiency, source: s.source }))

  async function save(next) {
    setBusy(true)
    setError(null)
    try {
      const { data } = await api.put('/students/me/skills', {
        skills: next.map((s) => ({ skill_id: s.id, proficiency: s.proficiency || null })),
      })
      onSaved(data)
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card" aria-labelledby="skills" aria-busy={busy}>
      <h2 id="skills" className="section-title mb-1">Skills</h2>
      <p className="mb-4 text-sm text-slate-600">Changes are saved as you make them.</p>
      <SkillPicker
        label="Add a skill"
        busy={busy}
        selected={[]}
        exclude={skills.map((s) => s.id)}
        onAdd={(skill) => save([...skills, skill])}
        onRemove={() => {}}
      />
      {skills.length === 0 ? (
        <Alert kind="info">No skills yet. Add a few, or upload your resume below and confirm the skills we find.</Alert>
      ) : (
        <ul className="mt-4 divide-y divide-slate-100" aria-label="Your skills">
          {skills.map((s) => (
            <li key={s.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
              <span className="font-medium">
                {s.name}
                {s.source === 'resume' && <span className="ml-2 text-xs font-normal text-slate-500">from resume</span>}
              </span>
              <span className="flex items-center gap-2 max-sm:w-full">
                <label className="sr-only" htmlFor={`prof-${s.id}`}>Proficiency in {s.name}</label>
                <select
                  id={`prof-${s.id}`} className="input w-36 py-1 max-sm:flex-1" value={s.proficiency || ''} disabled={busy}
                  onChange={(e) => save(skills.map((x) => (x.id === s.id ? { ...x, proficiency: e.target.value || null } : x)))}
                >
                  <option value="">Proficiency…</option>
                  <option value="beginner">Beginner</option>
                  <option value="intermediate">Intermediate</option>
                  <option value="advanced">Advanced</option>
                </select>
                <button type="button" className="btn-secondary py-1" disabled={busy} aria-label={`Remove ${s.name}`}
                  onClick={() => save(skills.filter((x) => x.id !== s.id))}>
                  Remove
                </button>
              </span>
            </li>
          ))}
        </ul>
      )}
      <div className="mt-3 max-lg:empty:hidden"><FieldErrors error={error} /></div>
    </section>
  )
}
