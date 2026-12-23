/**
 * X-ray hover: a round lens over `children` shows `inside`, a second layer with exactly the same size.
 * Mouse and touch move the lens; the button shows the whole layer, for keyboard users and anyone who prefers it.
 */
import { useRef, useState } from 'react'

export default function XrayCard({ children, inside, showLabel, hideLabel }) {
  const [full, setFull] = useState(false)
  const card = useRef(null)

  function onPointerMove(event) {
    const box = card.current.getBoundingClientRect()
    card.current.style.setProperty('--lens-x', `${event.clientX - box.left}px`)
    card.current.style.setProperty('--lens-y', `${event.clientY - box.top}px`)
  }

  return (
    <div>
      <div ref={card} className="xray relative mx-auto max-w-2xl touch-pan-y" data-full={full} onPointerMove={onPointerMove} onPointerDown={onPointerMove}>
        {children}
        <div className="xray-inside absolute inset-0" aria-hidden={!full}>{inside}</div>
        <span aria-hidden="true" className="xray-lens" />
      </div>
      <p className="mt-6 text-center">
        <button type="button" className="btn-secondary" aria-pressed={full} onClick={() => setFull(!full)}>{full ? hideLabel : showLabel}</button>
      </p>
    </div>
  )
}
