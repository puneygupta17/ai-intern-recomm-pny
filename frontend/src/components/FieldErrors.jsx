/** The per-field list a 422 VALIDATION_ERROR carries in details, shown under a form. */
export default function FieldErrors({ error }) {
  if (!error) return null
  const details = Array.isArray(error.details) ? error.details : []
  return (
    <div role="alert" className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-900">
      <p>{error.message}</p>
      {details.length > 0 && (
        <ul className="mt-1 list-disc pl-5">
          {details.map((d, i) => (
            <li key={i}>{d.field ? `${d.field}: ` : ''}{d.message}</li>
          ))}
        </ul>
      )}
    </div>
  )
}
