/** A labelled group of checkboxes for picking several ids from a short list (degrees, cities, …). */
export default function CheckboxGroup({ legend, options, value, onChange, hint, columns = 'sm:grid-cols-3' }) {
  function toggle(id) {
    onChange(value.includes(id) ? value.filter((v) => v !== id) : [...value, id])
  }
  return (
    <fieldset>
      <legend className="label">{legend}</legend>
      {hint && <p className="-mt-0.5 mb-1.5 text-xs text-slate-500">{hint}</p>}
      <div className={`grid grid-cols-2 gap-x-4 gap-y-1 ${columns}`}>
        {options.map((o) => (
          <label key={o.id} className="flex items-center gap-2 text-sm">
            <input type="checkbox" className="h-4 w-4 accent-indigo-600" checked={value.includes(o.id)} onChange={() => toggle(o.id)} />
            {o.name}
          </label>
        ))}
      </div>
    </fieldset>
  )
}
