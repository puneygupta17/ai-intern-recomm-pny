/** One recommendation (wireframe §8.6): score, reasons, skills, score breakdown and actions. */
import { Link } from 'react-router'

import InternshipMeta from './InternshipMeta.jsx'
import ScoreBreakdown from './ScoreBreakdown.jsx'
import SkillChips from './SkillChips.jsx'

export default function RecommendationCard({ item, onToggleSave, onDismiss, busy }) {
  const { internship: i, explanation: e } = item
  const detail = `/student/internships/${i.id}?source=recommendation`
  return (
    <article className="card card-hover" aria-labelledby={`rec-${i.id}`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id={`rec-${i.id}`} className="text-xl font-semibold">
            <Link to={detail} className="tap-area hover:underline focus-visible:outline-2 focus-visible:outline-indigo-600">
              {i.title}
            </Link>
          </h2>
          <p className="text-sm font-medium text-slate-700">{i.company.name}</p>
          <InternshipMeta internship={i} />
        </div>
        <p className="rounded-full bg-indigo-50 px-3 py-1 text-sm font-semibold text-indigo-800">
          {item.score_percent}% match
        </p>
      </div>

      {e.reasons.length > 0 && (
        <div className="mt-3">
          <h3 className="text-sm font-semibold text-slate-900">Why this fits</h3>
          <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-slate-700">
            {e.reasons.map((r) => (
              <li key={r.component}>{r.text}</li>
            ))}
          </ul>
        </div>
      )}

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

      <div className="mt-4">
        <ScoreBreakdown score={item.score} contributions={e.contributions} />
      </div>

      <div className="mt-4 flex flex-wrap justify-end gap-2">
        <button type="button" className="btn-secondary max-sm:grow" disabled={busy} onClick={() => onToggleSave(item)} aria-pressed={item.saved}>
          {item.saved ? '★ Saved' : '☆ Save'}
        </button>
        <button type="button" className="btn-secondary max-sm:grow" disabled={busy} onClick={() => onDismiss(item)}>
          Not interested
        </button>
        <Link to={detail} className="btn-primary max-sm:w-full">
          View and apply
        </Link>
      </div>
    </article>
  )
}
