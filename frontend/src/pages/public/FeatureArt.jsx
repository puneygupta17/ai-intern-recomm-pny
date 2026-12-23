/** Small pictures for the hover index on the students page. Sample content only. */
import Icon from '../../components/Icon.jsx'

const Tile = ({ children }) => <div className="rounded-xl bg-surface p-5 shadow-lift">{children}</div>
const Bar = ({ width, color = 'bg-bar' }) => <div className="h-2 rounded-full bg-slate-200"><div className={`h-2 rounded-full ${color} ${width}`} /></div>
const Chip = ({ children, tone }) => <span className={`rounded-full px-3 py-1 text-sm font-medium ${tone}`}>{children}</span>
const HAVE = 'bg-green-100 text-green-800'
const MISSING = 'bg-amber-100 text-amber-900'

const ART = {
  recommendations: <div className="space-y-4">{[['Data Analyst Intern', 'w-[88%]'], ['BI Intern', 'w-[70%]'], ['Reporting Intern', 'w-[52%]']].map(([role, width]) => <div key={role}><p className="mb-1.5 text-sm font-medium">{role}</p><Bar width={width} /></div>)}</div>,
  resume: <div className="flex items-center gap-4"><span className="grid h-24 w-20 shrink-0 place-items-center rounded-md bg-indigo-50 text-indigo-700"><Icon name="doc" className="h-10 w-10" /></span><div className="flex flex-wrap gap-1.5">{['Python', 'SQL', 'Excel'].map((s) => <Chip key={s} tone={HAVE}>{s}</Chip>)}</div></div>,
  gap: <div className="flex flex-wrap gap-2">{['✓ Python', '✓ SQL'].map((s) => <Chip key={s} tone={HAVE}>{s}</Chip>)}{['Learn Tableau', 'Learn Statistics'].map((s) => <Chip key={s} tone={MISSING}>{s}</Chip>)}</div>,
  search: <><div className="flex items-center gap-2 rounded-full border border-slate-300 px-4 py-2 text-sm text-slate-600"><Icon name="search" className="h-4 w-4" />Remote, design</div><div className="mt-4 space-y-3"><Bar width="w-0" /><Bar width="w-0" /><Bar width="w-0" /></div></>,
  saved: <div className="grid grid-cols-3 gap-3">{[1, 2, 3].map((n) => <span key={n} className="grid h-20 place-items-center rounded-md bg-indigo-50 text-indigo-700"><Icon name="bookmark" className="h-7 w-7" /></span>)}</div>,
  tracker: <ol className="space-y-3 text-sm font-medium">{[['Applied', true], ['Under review', true], ['Shortlisted', true], ['Selected', false]].map(([step, done]) => <li key={step} className="flex items-center gap-3"><span className={`grid h-6 w-6 place-items-center rounded-full ${done ? 'bg-indigo-600 text-white' : 'bg-slate-200'}`}>{done && <Icon name="check" className="h-3.5 w-3.5" />}</span>{step}</li>)}</ol>,
}

export default function FeatureArt({ name }) {
  return <Tile>{ART[name]}</Tile>
}
