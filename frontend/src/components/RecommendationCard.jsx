/**
 * One recommendation (wireframe §8.6): score, reasons, skills, score breakdown and actions.
 * `best` marks the top match: the only filled button of the list (the others are outlined in blue), and its details are open from the start.
 * Other cards show the strongest reason; the same card grows to show the rest.
 */
import { useId, useState } from 'react'
import { Link } from 'react-router'

import Icon from './Icon.jsx'
import InternshipMeta from './InternshipMeta.jsx'
import RollingNumber from './RollingNumber.jsx'
import SaveButton from './SaveButton.jsx'
import ScoreBreakdown from './ScoreBreakdown.jsx'
import SkillChips from './SkillChips.jsx'

export default function RecommendationCard({ item, best = false, onToggleSave, onDismiss, busy }) {
  const { internship: i, explanation: e } = item
  const [open, setOpen] = useState(best)
  const detailsId = useId()
  const [strongest, ...otherReasons] = e.reasons
  const hasMore = otherReasons.length + (e.matched_preferences?.length || 0) + e.matched_skills.length + e.missing_skills.length > 0
  const detail = `/student/internships/${i.id}?source=recommendation`
  return (
    <article className="card card-hover" aria-labelledby={`rec-${i.id}`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          {best && <p className="text-sm font-semibold text-indigo-700">Best match</p>}
          <h2 id={`rec-${i.id}`} className="text-xl font-semibold">
            <Link to={detail} className="tap-area hover:underline focus-visible:outline-2 focus-visible:outline-indigo-600">
              {i.title}
            </Link>
          </h2>
          <p className="text-sm font-medium text-slate-700">{i.company.name}</p>
          <InternshipMeta internship={i} />
        </div>
        <p className="rounded-full bg-indigo-50 px-3 py-1 text-sm font-semibold text-indigo-800">
          <RollingNumber text={`${item.score_percent}% match`} />
        </p>
      </div>

      {strongest && (
        <div className="mt-3">
          <h3 className="text-sm font-semibold text-slate-900">Why this fits</h3>
          <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-slate-700">
            <li>{strongest.text}</li>
            {open && otherReasons.map((r) => <li key={r.component}>{r.text}</li>)}
          </ul>
        </div>
      )}

      <div id={detailsId}>
        {open && hasMore && (
          <div className="grow-in">
            <div>
              {e.matched_preferences?.length > 0 && (
                <ul className="mt-3 flex flex-wrap gap-1.5" aria-label="Matches your preferences">
                  {e.matched_preferences.map((p) => (
                    <li key={p.type} className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs text-indigo-900">✓ {p.text}</li>
                  ))}
                </ul>
              )}

              <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:gap-6">
                {e.matched_skills.length > 0 && (
                  <div>
                    <p className="mb-1 text-xs font-medium text-slate-500">You have</p>
                    <SkillChips skills={e.matched_skills} variant="have" label="Skills you have" />
                  </div>
                )}
                {e.missing_skills.length > 0 && (
                  <div>
                    <p className="mb-1 text-xs font-medium text-slate-500">Missing</p>
                    <SkillChips skills={e.missing_skills} variant="missing" label="Skills you are missing" />
                  </div>
                )}
              </div>
            </div>
          </div>
        )}
      </div>

      <div className="mt-4">
        <ScoreBreakdown score={item.score} contributions={e.contributions} />
      </div>

      {hasMore && (
        <button type="button" className="btn-link mt-2" aria-expanded={open} aria-controls={detailsId} onClick={() => setOpen(!open)}>
          {open ? 'Show less' : 'Skills and reasons'} <span className="sr-only">for {i.title}</span>
          <Icon name="chevron" className={`h-4 w-4 transition-transform duration-300 ${open ? 'rotate-180' : ''}`} />
        </button>
      )}

      <div className="mt-4 flex flex-wrap justify-end gap-2">
        <SaveButton className="max-sm:grow" saved={item.saved} onToggle={() => onToggleSave(item)} />
        <button type="button" className="btn-secondary max-sm:grow" disabled={busy} onClick={() => onDismiss(item)}>
          Not interested
        </button>
        <Link to={detail} className={`${best ? 'btn-primary' : 'btn-outline'} max-sm:w-full`}>
          View and apply
        </Link>
      </div>
    </article>
  )
}
