/** Wireframe §8.12: tabs for recruiters, postings, users, skills and analytics. Arrow keys move between tabs. */
import { useRef, useState } from 'react'

import api from '../../api/client.js'
import { useApi } from '../../hooks/useApi.js'

import AnalyticsTab from './AnalyticsTab.jsx'
import PostingsTab from './PostingsTab.jsx'
import RecruitersTab from './RecruitersTab.jsx'
import SkillsTab from './SkillsTab.jsx'
import UsersTab from './UsersTab.jsx'

const TABS = [
  ['recruiters', 'Recruiters', RecruitersTab],
  ['postings', 'Postings', PostingsTab],
  ['users', 'Users', UsersTab],
  ['skills', 'Skills', SkillsTab],
  ['analytics', 'Analytics', AnalyticsTab],
]

export default function AdminPanel() {
  const [active, setActive] = useState('recruiters')
  const refs = useRef({})
  const ActivePanel = TABS.find(([key]) => key === active)[2]
  // Work waiting for the admin, shown on the tabs (wireframe §8.12). Refreshed when the tab changes.
  const pending = useApi(async (signal) => {
    const count = (path, status) => api.get(path, { params: { status, size: 1 }, signal }).then((r) => r.data.total)
    const [recruiters, postings] = await Promise.all([count('/admin/recruiters', 'pending'), count('/admin/internships', 'pending_approval')])
    return { recruiters, postings }
  }, [active])

  function onKeyDown(event) {
    const index = TABS.findIndex(([key]) => key === active)
    const move = { ArrowRight: 1, ArrowLeft: -1 }[event.key]
    if (!move) return
    const next = TABS[(index + move + TABS.length) % TABS.length][0]
    setActive(next)
    refs.current[next]?.focus()
  }

  return (
    <div className="space-y-4">
      <h1 className="page-title">Admin panel</h1>
      {/* On phones the tabs wrap onto a second line, so that every tab is in view */}
      <div role="tablist" aria-label="Admin sections" className="flex w-fit max-w-full flex-wrap gap-1 rounded-lg bg-slate-200 p-1" onKeyDown={onKeyDown}>
        {TABS.map(([key, text]) => (
          <button
            key={key} ref={(el) => (refs.current[key] = el)} type="button" role="tab" id={`tab-${key}`}
            aria-selected={active === key} aria-controls={`panel-${key}`} tabIndex={active === key ? 0 : -1}
            onClick={() => setActive(key)}
            className={`relative grow rounded-[0.625rem] px-4 py-1.5 pointer-coarse:min-h-11 sm:grow-0 text-sm font-medium transition focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-indigo-600 ${
              active === key ? 'bg-surface text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'}`}
          >
            {text}{' '}
            {pending.data?.[key] > 0 && (
              <span className="ml-1.5 rounded-full bg-amber-100 px-1.5 text-xs text-amber-900">
                {pending.data[key]}{' '}<span className="sr-only">pending</span>
              </span>
            )}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`panel-${active}`} aria-labelledby={`tab-${active}`}>
        <ActivePanel />
      </div>
    </div>
  )
}
