/** Response times per API endpoint since the server process started (NFR-01 to NFR-03). */
import api from '../../api/client.js'
import ErrorState from '../../components/ErrorState.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import { useApi } from '../../hooks/useApi.js'

const ms = (value) => `${Math.round(value)} ms`

function verdict(row) {
  if (row.within_target === null) return <span className="text-slate-600">Too few requests</span>
  return row.within_target ? 'Within target' : <strong className="text-danger">Too slow</strong>
}

export default function PerformanceCard() {
  const { data, error, loading, reload } = useApi((signal) => api.get('/admin/performance', { signal }).then((r) => r.data), [])
  if (loading && !data) return <LoadingState variant="table" />
  if (error) return <ErrorState error={error} onRetry={reload} />
  return (
    <section className="card" aria-labelledby="response-times">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="response-times" className="font-semibold">Response times</h2>
        <button type="button" className="btn-secondary py-1" disabled={loading} onClick={reload}>Refresh</button>
      </div>
      <p className="mt-1 text-sm text-slate-600">
        95% of requests are faster than the p95 time. Counted since the server started on {new Date(data.since).toLocaleString('en-IN')},
        for the last {data.samples_per_route} requests of each endpoint.
      </p>
      {data.routes.length === 0 ? <p className="mt-2 text-sm text-slate-600">No requests yet.</p> : (
        <div className="relative mt-3 overflow-x-auto">
          <table role="table" className="table-stack w-full text-sm">
            <caption className="sr-only">Response times per endpoint, slowest first</caption>
            <thead role="rowgroup" className="text-left text-xs uppercase tracking-wide text-slate-500">
              <tr role="row">
                {['Endpoint', 'Requests', 'Server errors', 'Median', 'p95', 'Target', 'Result'].map((name) => (
                  <th key={name} scope="col" role="columnheader" className="px-4 py-2">{name}</th>
                ))}
              </tr>
            </thead>
            <tbody role="rowgroup">
              {data.routes.map((r) => (
                <tr role="row" key={`${r.method} ${r.route}`} className="border-t border-slate-100">
                  <td role="cell" className="px-4 py-2 font-medium break-all">{r.method} {r.route.replace('/api/v1', '')}</td>
                  <td role="cell" data-label="Requests" className="px-4 py-2">{r.requests}</td>
                  <td role="cell" data-label="Server errors" className="px-4 py-2">{r.server_errors}</td>
                  <td role="cell" data-label="Median" className="px-4 py-2 whitespace-nowrap">{ms(r.p50_ms)}</td>
                  <td role="cell" data-label="p95" className="px-4 py-2 whitespace-nowrap">{ms(r.p95_ms)}</td>
                  <td role="cell" data-label="Target" className="px-4 py-2 whitespace-nowrap">{ms(r.target_ms)}</td>
                  <td role="cell" data-label="Result" className="px-4 py-2">{verdict(r)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
