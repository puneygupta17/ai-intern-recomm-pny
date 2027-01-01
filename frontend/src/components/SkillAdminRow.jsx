/** One dictionary skill in the admin Skills tab: rename, aliases, usage, deactivate, merge (FR-A-05). */
import { useState } from 'react'

import api from '../api/client.js'
import Modal from './Modal.jsx'
import SkillPicker from './SkillPicker.jsx'
import { useSingleFlight } from './useSingleFlight.js'

// Phones: the three buttons share one line
const ACTION = 'btn-secondary grow whitespace-nowrap px-2 py-1 sm:grow-0 sm:px-4.5'

export default function SkillAdminRow({ skill, onChanged, onError }) {
  const [alias, setAlias] = useState('')
  const [newName, setNewName] = useState(null) // null: not renaming
  const [merging, setMerging] = useState(false)
  const [target, setTarget] = useState(null)

  const [busy, once] = useSingleFlight()

  const run = (request) =>
    once(async () => {
      onError(null)
      try {
        await request()
        onChanged()
      } catch (err) {
        onError(err)
      }
    })

  return (
    <li className="card py-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="font-medium">
            {skill.name} <span className="text-xs font-normal text-slate-500">{skill.skill_type}</span>
            {skill.case_sensitive && <span className="ml-2 rounded bg-slate-200 px-1.5 text-xs">case-sensitive</span>}
            {!skill.is_active && <span className="ml-2 rounded bg-slate-200 px-1.5 text-xs">inactive</span>}
          </p>
          <p className="text-xs text-slate-600">Used by {skill.usage.students} students and {skill.usage.internships} internships</p>
        </div>
        <div className="flex w-full gap-1.5 sm:w-auto sm:gap-2">
          <button type="button" className={ACTION} onClick={() => setNewName(skill.name)}>Rename</button>
          <button type="button" className={ACTION} disabled={busy} onClick={() => run(() => api.patch(`/admin/skills/${skill.id}`, { is_active: !skill.is_active }))}>
            {skill.is_active ? 'Deactivate' : 'Activate'}
          </button>
          <button type="button" className={ACTION} disabled={busy} onClick={() => setMerging(true)}>Merge into…</button>
        </div>
      </div>
      {newName !== null && (
        <form className="mt-2 flex flex-wrap items-center gap-2" onSubmit={(e) => {
          e.preventDefault()
          const name = newName.trim()
          if (name && name !== skill.name) run(async () => { await api.patch(`/admin/skills/${skill.id}`, { name }); setNewName(null) })
        }}>
          <label htmlFor={`rename-${skill.id}`} className="text-sm text-slate-600">New name for {skill.name}</label>
          <input id={`rename-${skill.id}`} className="input w-full py-1 sm:w-48" value={newName} onChange={(e) => setNewName(e.target.value)} maxLength={80} autoFocus />
          <button type="submit" className="btn-primary py-1" disabled={busy || !newName.trim() || newName.trim() === skill.name}>Save name</button>
          <button type="button" className="btn-secondary py-1" onClick={() => setNewName(null)}>Cancel</button>
        </form>
      )}
      <div className="mt-2 flex flex-wrap items-center gap-1.5 text-sm pointer-coarse:gap-2">
        <span className="text-slate-600">Aliases:</span>
        {skill.aliases.length === 0 && <span className="text-slate-500">none</span>}
        {skill.aliases.map((a) => (
          <span key={a.id} className="flex items-center gap-1 rounded-full bg-slate-100 py-0.5 pl-2.5 pr-1">
            {a.alias}
            <button type="button" aria-label={`Remove alias ${a.alias}`} className="tap-area rounded-full px-1.5 pointer-coarse:size-8 hover:bg-slate-200"
              onClick={() => run(() => api.delete(`/admin/skills/${skill.id}/aliases/${a.id}`))}>×</button>
          </span>
        ))}
        <form className="flex w-full items-center gap-1 sm:w-auto" onSubmit={(e) => { e.preventDefault(); if (alias.trim()) run(async () => { await api.post(`/admin/skills/${skill.id}/aliases`, { alias: alias.trim() }); setAlias('') }) }}>
          <label htmlFor={`alias-${skill.id}`} className="sr-only">New alias for {skill.name}</label>
          <input id={`alias-${skill.id}`} className="input w-full py-1 sm:w-36" placeholder="+ alias" value={alias} onChange={(e) => setAlias(e.target.value)} maxLength={80} />
        </form>
      </div>
      {merging && (
        <Modal title={`Merge "${skill.name}" into another skill`} onClose={() => setMerging(false)}>
          <p className="mb-3 text-sm text-slate-700">
            Every student and internship using {skill.name} moves to the skill you choose, and “{skill.name}” becomes one of its aliases. This cannot be undone.
          </p>
          {/* Phones: make room for the open list of suggestions, which the dialog would otherwise cut off */}
          <div className="max-sm:has-aria-expanded:min-h-80">
            <SkillPicker label="Merge into" selected={target ? [target] : []} exclude={[skill.id]} onAdd={setTarget} onRemove={() => setTarget(null)} />
          </div>
          <div className="mt-5 flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setMerging(false)}>Cancel</button>
            <button type="button" className="btn-danger" disabled={!target}
              onClick={() => { setMerging(false); run(() => api.post(`/admin/skills/${skill.id}/merge`, { into_skill_id: target.id })) }}>
              Merge
            </button>
          </div>
        </Modal>
      )}
    </li>
  )
}
