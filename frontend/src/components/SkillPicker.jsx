/**
 * Choose skills from the dictionary (FR-S-04): type a name or an alias ("reactjs") and pick a match.
 * A combobox with a listbox: arrow keys move, Enter picks, Escape closes.
 */
import { useEffect, useId, useState } from 'react'

import api from '../api/client.js'

export default function SkillPicker({ label, selected, onAdd, onRemove, exclude = [], placeholder = 'Type a skill…', busy = false }) {
  const inputId = useId()
  const listId = useId()
  const [query, setQuery] = useState('')
  const [results, setResults] = useState({ q: '', items: [] })
  const [active, setActive] = useState(0)
  const [open, setOpen] = useState(false)

  // Search only when the text changes. Already-chosen skills are filtered out at render time, so this
  // effect does not depend on the `selected`/`exclude` arrays (new on every render of the parent).
  useEffect(() => {
    const q = query.trim()
    if (!q) return
    const controller = new AbortController()
    const timer = setTimeout(() => {
      api.get('/skills', { params: { q, size: 8 }, signal: controller.signal })
        .then(({ data }) => {
          setResults({ q, items: data.items })
          setActive(0)
          setOpen(true)
        })
        .catch(() => {})
    }, 200) // wait for a pause in typing
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [query])

  const taken = new Set([...selected.map((s) => s.id), ...exclude])
  const shown = query.trim() ? results.items.filter((s) => !taken.has(s.id)) : []
  const noMatch = open && results.q === query.trim() && results.items.length === 0

  function onChange(event) {
    setQuery(event.target.value)
    if (!event.target.value.trim()) setOpen(false)
  }

  function pick(skill) {
    if (busy) return // the previous change is still saving
    onAdd(skill)
    setQuery('')
    setOpen(false)
  }

  function onKeyDown(event) {
    if (event.key === 'ArrowDown') {
      event.preventDefault()
      setActive((i) => Math.min(i + 1, shown.length - 1))
    } else if (event.key === 'ArrowUp') {
      event.preventDefault()
      setActive((i) => Math.max(i - 1, 0))
    } else if (event.key === 'Enter') {
      event.preventDefault() // Enter in this box never submits the form around it
      // Only pick from the answer to what is typed now; older suggestions may still be on screen
      if (open && results.q === query.trim() && shown[active]) pick(shown[active])
    } else if (event.key === 'Escape' && open && (shown.length > 0 || noMatch)) {
      event.preventDefault()
      event.stopPropagation() // close the list only, not a dialog around the picker
      setOpen(false)
    }
  }

  return (
    <div>
      <label htmlFor={inputId} className="label">
        {label}
      </label>
      {selected.length > 0 && (
        <ul className="mb-2 flex flex-wrap gap-1.5 pointer-coarse:gap-3" aria-label={`Selected: ${label}`}>
          {selected.map((s) => (
            <li key={s.id} className="flex items-center gap-1 rounded-full bg-indigo-50 py-0.5 pl-2.5 pr-1 text-sm text-indigo-900">
              {s.name}
              <button
                type="button"
                className="tap-area rounded-full px-1.5 text-indigo-700 hover:bg-indigo-100 focus-visible:outline-2 focus-visible:outline-indigo-600"
                aria-label={`Remove ${s.name}`}
                onClick={() => onRemove(s)}
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="relative">
        <input
          id={inputId}
          className="input"
          role="combobox"
          aria-expanded={open && shown.length > 0}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-activedescendant={open && shown[active] ? `${listId}-${shown[active].id}` : undefined}
          value={query}
          readOnly={busy}
          placeholder={placeholder}
          autoComplete="off"
          onChange={onChange}
          onKeyDown={onKeyDown}
          onBlur={() => setTimeout(() => setOpen(false), 150)}
        />
        {noMatch && (
          <p role="status" className="absolute z-20 mt-1 w-full rounded-md border border-slate-200 bg-surface px-3 py-1.5 text-sm text-slate-600 shadow-lg">
            No match
          </p>
        )}
        {open && shown.length > 0 && (
          <ul id={listId} role="listbox" className="absolute z-20 mt-1 max-h-60 w-full overflow-auto rounded-md border border-slate-200 bg-surface py-1 shadow-lg">
            {shown.map((s, i) => (
              <li
                key={s.id}
                id={`${listId}-${s.id}`}
                role="option"
                aria-selected={i === active}
                className={`cursor-pointer px-3 py-1.5 text-sm pointer-coarse:py-3 ${i === active ? 'bg-indigo-50 text-indigo-900' : ''}`}
                onMouseDown={(e) => {
                  e.preventDefault()
                  pick(s)
                }}
              >
                {s.name} <span className="text-xs text-slate-500">{s.skill_type}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
