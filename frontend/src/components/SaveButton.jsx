/**
 * The Save / Saved toggle. It changes at once and goes back if the request fails, so a click never waits for
 * the server. Saving is confirmed with a pulse. A double click sends one request, so the button cannot end up
 * showing the opposite of what the server holds. `onToggle` must return the promise of the request.
 */
import { useState } from 'react'

import Icon from './Icon.jsx'
import IconSwap from './IconSwap.jsx'
import { useSingleFlight } from './useSingleFlight.js'

export default function SaveButton({ saved, onToggle, className = '' }) {
  const [sending, run] = useSingleFlight()
  const [chosen, setChosen] = useState(null) // what the last click asked for
  const on = sending ? chosen : saved

  const toggle = () => run(() => {
    setChosen(!saved)
    return onToggle()
  })

  return (
    <button type="button" className={`btn-secondary ${className}`} aria-pressed={on} onClick={toggle}>
      <span className={`grid ${on && chosen ? 'pulse-once' : ''}`}>
        <IconSwap on={on} whenOff={<Icon name="bookmark" className="h-[18px] w-[18px]" />}
          whenOn={<Icon name="bookmark" className="h-[18px] w-[18px] fill-current text-indigo-700" />} />
      </span>
      {on ? 'Saved' : 'Save'}
    </button>
  )
}
