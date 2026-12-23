/** Shown when there is nothing to list, always with a next step when one exists (NFR-17). */
export default function EmptyState({ title, message, action }) {
  return (
    <div className="dark-edge rounded-xl bg-surface px-6 py-12 text-center">
      <h2 className="text-xl font-semibold text-slate-900">{title}</h2>
      {message && <p className="mx-auto mt-1 max-w-md text-sm text-slate-600">{message}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}
