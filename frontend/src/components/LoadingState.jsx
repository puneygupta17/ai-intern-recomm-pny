/**
 * Loading placeholder: grey cards in the shape of the content that is coming (NFR-17).
 * `variant` picks the shape; `heading` adds a title bar for pages that have no title until the data arrives.
 * Screen readers get only `label`; the shapes are hidden from them.
 */
const LINES = ['w-full', 'w-11/12', 'w-4/5', 'w-2/3', 'w-5/6']

function Bar({ className }) {
  return <div className={`skeleton ${className}`} />
}

function Lines({ count }) {
  return (
    <div className="space-y-3">
      {Array.from({ length: count }, (_, k) => <Bar key={k} className={`h-3.5 ${LINES[k % LINES.length]}`} />)}
    </div>
  )
}

/** Same outline as ListingCard and RecommendationCard: title, company, details, skill chips, buttons. */
function ListingShape() {
  return (
    <div className="card">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1 space-y-2.5">
          <Bar className="h-5 w-3/5" />
          <Bar className="h-3.5 w-2/5" />
          <Bar className="h-3.5 w-1/2" />
        </div>
        <Bar className="h-9 w-24 rounded-full" />
      </div>
      <div className="mt-4 flex gap-2">
        <Bar className="h-6 w-16 rounded-full" />
        <Bar className="h-6 w-20 rounded-full" />
        <Bar className="h-6 w-14 rounded-full" />
      </div>
    </div>
  )
}

function TextCard({ lines = 3, className = '' }) {
  return (
    <div className={`card ${className}`}>
      <Bar className="mb-5 h-5 w-2/5" />
      <Lines count={lines} />
    </div>
  )
}

const SHAPES = {
  // Lists of internships
  cards: () => <div className="space-y-4">{[1, 2, 3].map((k) => <ListingShape key={k} />)}</div>,
  // Admin lists: one short card per row
  rows: () => (
    <div className="space-y-2">
      {[1, 2, 3, 4, 5].map((k) => (
        <div key={k} className="card flex items-center justify-between gap-3 py-3">
          <div className="flex-1 space-y-2">
            <Bar className="h-4 w-2/5" />
            <Bar className="h-3 w-3/5" />
          </div>
          <Bar className="h-8 w-20 rounded-full" />
        </div>
      ))}
    </div>
  ),
  // Tables sit in a single card
  table: () => (
    <div className="divide-y divide-slate-100 rounded-xl bg-surface shadow-card">
      {[1, 2, 3, 4, 5].map((k) => (
        <div key={k} className="flex items-center gap-6 px-4 py-4">
          <Bar className="h-4 flex-1" />
          <Bar className="h-4 w-1/5" />
          <Bar className="h-6 w-20 rounded-full" />
        </div>
      ))}
    </div>
  ),
  // Dashboard and internship detail: a wide card, a 2/3 + 1/3 row, a wide card
  overview: () => (
    <div className="space-y-6">
      <TextCard lines={1} />
      <div className="grid gap-6 lg:grid-cols-3">
        <TextCard lines={5} className="lg:col-span-2" />
        <TextCard lines={4} />
      </div>
      <TextCard lines={2} />
    </div>
  ),
  // Admin analytics: four small cards, then two wide ones
  stats: () => (
    <div className="space-y-4">
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">{[1, 2, 3, 4].map((k) => <TextCard key={k} />)}</div>
      <div className="grid gap-4 md:grid-cols-2">{[1, 2].map((k) => <TextCard key={k} lines={5} />)}</div>
    </div>
  ),
  // Labels and inputs
  form: () => (
    <div className="card space-y-5">
      {[1, 2, 3, 4].map((k) => (
        <div key={k} className="space-y-2">
          <Bar className="h-3.5 w-28" />
          <Bar className="h-10 w-full" />
        </div>
      ))}
      <Bar className="ml-auto h-9 w-28 rounded-full" />
    </div>
  ),
  // Inside a dialog, which is already a card
  text: () => <Lines count={6} />,
}

export default function LoadingState({ label = 'Loading…', variant = 'cards', heading = false, className = '' }) {
  const Shape = SHAPES[variant]
  return (
    <div role="status" className={className}>
      <span className="sr-only">{label}</span>
      <div aria-hidden="true" className="space-y-6">
        {heading && <Bar className="h-9 w-64 max-w-full" />}
        <Shape />
      </div>
    </div>
  )
}
