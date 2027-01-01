/** FR-A-06: counts straight from the API (each is a direct database count). */
import api from '../../api/client.js'
import ErrorState from '../../components/ErrorState.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import { useApi } from '../../hooks/useApi.js'
import { label } from '../../utils/format.js'
import PerformanceCard from './PerformanceCard.jsx'

function Counts({ title, counts }) {
  const entries = Object.entries(counts)
  const total = entries.reduce((sum, [, n]) => sum + n, 0)
  return (
    <section className="card" aria-label={title}>
      <h2 className="font-semibold">{title} <span className="font-normal text-slate-500">({total})</span></h2>
      {entries.length === 0 ? <p className="mt-2 text-sm text-slate-600">None yet.</p> : (
        <dl className="mt-3 space-y-2 text-sm">
          {entries.map(([key, n]) => (
            <div key={key} className="grid grid-cols-[1fr_auto]">
              <dt>{label(key)}</dt>
              <dd className="font-medium">{n}</dd>
              <dd className="col-span-2 mt-0.5 h-1.5 rounded-full bg-slate-100" aria-hidden="true">
                <div className="bar-fill h-1.5 rounded-full bg-bar" style={{ width: `${total ? (n / total) * 100 : 0}%` }} />
              </dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  )
}

export default function AnalyticsTab() {
  const { data, error, loading, reload } = useApi((signal) => api.get('/admin/analytics', { signal }).then((r) => r.data), [])
  if (loading) return <LoadingState variant="stats" />
  if (error) return <ErrorState error={error} onRetry={reload} />
  const r = data.recommendations
  return (
    <div className="space-y-4">
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <Counts title="Users by role" counts={data.users.by_role} />
        <Counts title="Users by status" counts={data.users.by_status} />
        <Counts title="Internships by status" counts={data.internships.by_status} />
        <Counts title="Applications by status" counts={data.applications.by_status} />
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        <section className="card" aria-labelledby="top-skills">
          <h2 id="top-skills" className="font-semibold">Most-demanded skills <span className="font-normal text-slate-500">(open postings)</span></h2>
          <ol className="mt-3 list-decimal space-y-1 pl-5 text-sm">
            {data.top_demanded_skills.map((s) => <li key={s.skill.id}>{s.skill.name} — {s.internships}</li>)}
          </ol>
        </section>
        <section className="card" aria-labelledby="recs">
          <h2 id="recs" className="font-semibold">Recommendations</h2>
          <dl className="mt-3 grid grid-cols-2 gap-3 text-sm">
            <dt className="text-slate-600">Lists served</dt><dd className="font-medium">{r.lists_served}</dd>
            <dt className="text-slate-600">Items shown</dt><dd className="font-medium">{r.items_shown}</dd>
            <dt className="text-slate-600">Distinct student–internship pairs</dt><dd className="font-medium">{r.distinct_recommended_pairs}</dd>
            <dt className="text-slate-600">Applications from recommendations</dt><dd className="font-medium">{r.applications_from_recommendations}</dd>
            <dt className="text-slate-600">Conversion</dt><dd className="font-medium">{(r.conversion_rate * 100).toFixed(1)}%</dd>
          </dl>
        </section>
      </div>
      <PerformanceCard />
    </div>
  )
}
