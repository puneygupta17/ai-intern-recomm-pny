/** Shown when there is nothing to list, always with a next step when one exists (NFR-17). `heading="h1"` if it is the page's title. */
export default function EmptyState({ title, message, action, heading: Heading = 'h2' }) {
  return (
    <div className="dark-edge rounded-xl bg-surface px-6 py-12 text-center">
      <Heading className="text-xl font-semibold text-slate-900">{title}</Heading>
      {message && <p className="mx-auto mt-1 max-w-md text-sm text-slate-600">{message}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}
