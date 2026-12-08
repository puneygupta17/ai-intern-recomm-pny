const STYLES = {
  error: 'border-red-200 bg-red-50 text-red-900',
  success: 'border-green-200 bg-green-50 text-green-900',
  info: 'border-sky-200 bg-sky-50 text-sky-900',
  warning: 'border-amber-200 bg-amber-50 text-amber-900',
}

/** An inline message. Errors use role="alert" so screen readers announce them at once. */
export default function Alert({ kind = 'info', children }) {
  if (!children) return null
  return (
    <div role={kind === 'error' ? 'alert' : 'status'} className={`rounded-md border px-4 py-3 text-sm ${STYLES[kind]}`}>
      {children}
    </div>
  )
}
