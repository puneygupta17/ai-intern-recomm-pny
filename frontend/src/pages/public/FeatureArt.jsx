/** Small pictures for the hover index on the students page. They show the feature, not made-up listings or results. */
import Icon from '../../components/Icon.jsx'

const Tile = ({ children }) => <div className="rounded-xl bg-surface p-5 shadow-lift">{children}</div>
const Line = () => <div className="h-2 rounded-full bg-slate-200" />
const Chip = ({ children, tone }) => <span className={`rounded-full px-3 py-1 text-sm font-medium ${tone}`}>{children}</span>
const HAVE = 'bg-green-100 text-green-800'
const MISSING = 'bg-amber-100 text-amber-900'

const numbered = (items) => (
  <ol className="space-y-3 text-sm font-medium">
    {items.map((text, n) => <li key={text} className="flex items-center gap-3"><span className="grid h-6 w-6 place-items-center rounded-full bg-indigo-600 text-xs text-white">{n + 1}</span>{text}</li>)}
  </ol>
)

const ART = {
  recommendations: numbered(['Best fit first', 'Then the next best', 'Each with its reasons']),
  resume: <div className="flex items-center gap-4"><span className="grid h-24 w-20 shrink-0 place-items-center rounded-md bg-indigo-50 text-indigo-700"><Icon name="doc" className="h-10 w-10" /></span><div className="flex flex-wrap gap-1.5"><Chip tone={HAVE}>Skills found</Chip><Chip tone={MISSING}>You confirm</Chip></div></div>,
  gap: <div className="flex flex-wrap gap-2"><Chip tone={HAVE}>✓ Skills you have</Chip><Chip tone={MISSING}>Skills to learn</Chip></div>,
  search: <><div className="flex items-center gap-2 rounded-full border border-slate-300 px-4 py-2 text-sm text-slate-600"><Icon name="search" className="h-4 w-4" />Search in India</div><div className="mt-4 space-y-3"><Line /><Line /><Line /></div></>,
  saved: <div className="grid grid-cols-3 gap-3">{[1, 2, 3].map((n) => <span key={n} className="grid h-20 place-items-center rounded-md bg-indigo-50 text-indigo-700"><Icon name="bookmark" className="h-7 w-7" /></span>)}</div>,
  tracker: numbered(['Applied', 'Under review', 'Shortlisted', 'Selected']),
}

export default function FeatureArt({ name }) {
  return <Tile>{ART[name]}</Tile>
}
