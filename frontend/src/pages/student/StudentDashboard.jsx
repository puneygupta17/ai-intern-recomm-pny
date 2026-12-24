/** Wireframe §8.4: completeness, top matches, skills to learn next, application counts. */
import { Link } from 'react-router'

import api from '../../api/client.js'
import EmptyState from '../../components/EmptyState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import StatusBadge from '../../components/StatusBadge.jsx'
import { useApi } from '../../hooks/useApi.js'
import { useAuth } from '../../hooks/useAuth.js'
import { completeness } from '../../utils/profile.js'

export default function StudentDashboard() {
  const { user } = useAuth()
  const { data, error, loading, reload } = useApi(async (signal) => {
    const [profile, recs, gap, apps] = await Promise.all([
      api.get('/students/me/profile', { signal }),
      api.get('/students/me/recommendations', { params: { n: 3 }, signal }),
      api.get('/students/me/skill-gap', { params: { n: 10 }, signal }),
      api.get('/students/me/applications', { params: { size: 100 }, signal }),
    ])
    return { profile: profile.data, recs: recs.data, gap: gap.data, apps: apps.data }
  }, [])

  if (loading) return <LoadingState variant="overview" heading />
  if (error) return <ErrorState error={error} onRetry={reload} />

  const { percent, next } = completeness(data.profile)
  const counts = {}
  data.apps.items.forEach((a) => (counts[a.status] = (counts[a.status] || 0) + 1))

  return (
    <div className="space-y-6">
      <h1 className="page-title">Welcome, {user.full_name.split(' ')[0]}</h1>

      <section className="card" aria-labelledby="completeness">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="completeness" className="section-title">Profile completeness</h2>
          {next && <Link to="/student/profile" className="btn-link">Next: {next} →</Link>}
        </div>
        <div className="mt-4 h-1.5 w-full rounded-full bg-slate-200" role="progressbar" aria-valuenow={percent} aria-valuemin={0} aria-valuemax={100} aria-label="Profile completeness">
          <div className="bar-fill h-1.5 rounded-full bg-bar" style={{ width: `${percent}%` }} />
        </div>
        <p className="mt-1 text-sm text-slate-600">{percent}% complete</p>
      </section>

      <div className="grid gap-6 lg:grid-cols-3">
        <section className="card lg:col-span-2" aria-labelledby="top-matches">
          <h2 id="top-matches" className="section-title">Top matches</h2>
          {data.recs.items.length === 0 ? (
            <p className="mt-2 text-sm text-slate-600">
              {data.recs.reason === 'PROFILE_INCOMPLETE'
                ? 'Add skills or interests to your profile to get recommendations.'
                : 'No open internships match your eligibility right now.'}
            </p>
          ) : (
            <ul className="mt-3 divide-y divide-slate-100">
              {data.recs.items.map((r) => (
                <li key={r.internship.id} className="flex items-center justify-between gap-3 py-2 pointer-coarse:py-2.5">
                  <Link to={`/student/internships/${r.internship.id}?source=recommendation`} className="tap-area min-w-0 hover:underline">
                    <span className="font-medium">{r.internship.title}</span>
                    <span className="text-slate-600"> — {r.internship.company.name}</span>
                  </Link>
                  <span className="shrink-0 text-sm font-semibold text-indigo-800">{r.score_percent}%</span>
                </li>
              ))}
            </ul>
          )}
          <Link to="/student/recommendations" className="btn-secondary mt-4">See all recommendations</Link>
        </section>

        <section className="card" aria-labelledby="learn-next">
          <h2 id="learn-next" className="section-title">Skills to learn next</h2>
          {data.gap.skills.length === 0 ? (
            <p className="mt-2 text-sm text-slate-600">
              {data.gap.based_on > 0
                ? 'No missing skills across your top matches.'
                : data.recs.reason === 'PROFILE_INCOMPLETE'
                  ? 'Add skills to see what to learn.'
                  : 'No matches to compare yet.'}
            </p>
          ) : (
            <ol className="mt-3 list-decimal space-y-1 pl-5 text-sm">
              {data.gap.skills.slice(0, 5).map((g) => (
                <li key={g.skill.id}>
                  <span className="font-medium">{g.skill.name}</span>{' '}
                  <span className="text-slate-600">(needed by {g.needed_by} of {data.gap.based_on})</span>
                </li>
              ))}
            </ol>
          )}
        </section>
      </div>

      <section className="card" aria-labelledby="my-apps">
        <h2 id="my-apps" className="section-title">My applications</h2>
        {data.apps.total === 0 ? (
          <EmptyState title="No applications yet" message="Apply from a recommendation or a search result." />
        ) : (
          <ul className="mt-3 flex flex-wrap gap-3">
            {Object.entries(counts).map(([status, n]) => (
              <li key={status} className="flex items-center gap-2 text-sm">
                <StatusBadge status={status} /> {n}
              </li>
            ))}
          </ul>
        )}
        <Link to="/student/applications" className="btn-link mt-3">View all applications →</Link>
      </section>
    </div>
  )
}
