/** A failed load, with the server's message and a Retry button (NFR-17). */
export default function ErrorState({ error, onRetry, title = 'Something went wrong' }) {
  return (
    <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-5 py-4 text-red-900">
      <p className="font-medium">{title}</p>
      <p className="mt-1 text-sm">{error?.message || 'Please try again.'}</p>
      {onRetry && (
        <button type="button" className="btn-secondary mt-3" onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  )
}
