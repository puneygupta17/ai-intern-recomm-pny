/**
 * The Save / Saved toggle. A double click sends one request, so the button cannot end up showing the
 * opposite of what the server holds. `onToggle` must return the promise of the request.
 */
import { useSingleFlight } from './useSingleFlight.js'

export default function SaveButton({ saved, onToggle, disabled = false, className = '' }) {
  const [, run] = useSingleFlight()
  return (
    <button type="button" className={`btn-secondary ${className}`} disabled={disabled} aria-pressed={saved}
      onClick={() => run(onToggle)}>
      {saved ? '★ Saved' : '☆ Save'}
    </button>
  )
}
