/**
 * How a match score is made: one bar segment per component, sized by its contribution (weight × value).
 * The contributions add up to the score (FR-E-04). The bar has a text label for screen readers, and
 * the table below gives the same numbers as text (NFR-16).
 */
import { label } from '../utils/format.js'

const ORDER = ['skill', 'semantic', 'preference', 'collaborative']
const COLOURS = { skill: 'bg-bar', semantic: 'bg-sky-500', preference: 'bg-amber-500', collaborative: 'bg-emerald-500' }

export default function ScoreBreakdown({ score, contributions, components, weights, showTable = false }) {
  const parts = ORDER.filter((k) => (contributions?.[k] || 0) > 0)
  const summary = parts.map((k) => `${label(k)} ${contributions[k].toFixed(2)}`).join(', ')
  return (
    <div>
      <div
        className="flex h-1.5 w-full overflow-hidden rounded-full bg-slate-200"
        role="img"
        aria-label={`Match score ${Math.round(score * 100)}%: ${summary || 'no matching signals'}`}
      >
        {parts.map((k) => (
          <div key={k} className={`bar-fill ${COLOURS[k]}`} style={{ width: `${contributions[k] * 100}%` }} />
        ))}
      </div>
      <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600" aria-hidden="true">
        {parts.map((k) => (
          <li key={k} className="flex items-center gap-1.5">
            <span className={`inline-block h-2 w-2 rounded-full ${COLOURS[k]}`} />
            {label(k)}
          </li>
        ))}
      </ul>
      {showTable && (
        <table className="mt-3 w-full text-sm">
          <caption className="sr-only">Score breakdown</caption>
          <thead>
            <tr className="text-left text-xs text-slate-500">
              <th className="py-1 font-medium">Component</th>
              <th className="py-1 text-right font-medium">Value</th>
              <th className="py-1 text-right font-medium">Weight</th>
              <th className="py-1 text-right font-medium">Contribution</th>
            </tr>
          </thead>
          <tbody>
            {ORDER.map((k) => (
              <tr key={k} className="border-t border-slate-100">
                <td className="py-1">{label(k)}</td>
                <td className="py-1 text-right">{components?.[k] == null ? 'n/a' : components[k].toFixed(2)}</td>
                <td className="py-1 text-right">{(weights?.[k] ?? 0).toFixed(2)}</td>
                <td className="py-1 text-right">{(contributions?.[k] ?? 0).toFixed(2)}</td>
              </tr>
            ))}
            <tr className="border-t border-slate-300 font-semibold">
              <td className="py-1" colSpan={3}>Total</td>
              <td className="py-1 text-right">{score.toFixed(2)}</td>
            </tr>
          </tbody>
        </table>
      )}
    </div>
  )
}
