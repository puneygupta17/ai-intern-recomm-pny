/**
 * Dialog that traps focus while open and closes on Escape (NFR-16, design §9.7).
 * Focus returns to the element that opened it. On phones it is a sheet from the bottom, in reach of the thumb;
 * its header can be dragged down to close it. Escape, the buttons and a tap beside it work everywhere.
 */
import { useEffect, useId, useRef } from 'react'

import { lockScroll } from '../utils/scrollLock.js'
import { isSheet, startSheetDrag } from '../utils/sheetDrag.js'

const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'

export default function Modal({ title, onClose, children }) {
  const titleId = useId()
  const sheet = useRef(null)
  const panel = useRef(null)
  // Callers pass an inline onClose, new on every render: keep the latest in a ref so the effect below
  // runs once per opening (re-running it would move focus on every parent render).
  const closeRef = useRef(onClose)
  useEffect(() => {
    closeRef.current = onClose
  })

  useEffect(() => {
    const opener = document.activeElement
    const focusables = () => [...panel.current.querySelectorAll(FOCUSABLE)]
    const start = focusables()[0]
    // On a phone, focusing a text field would open the keyboard over a sheet that has not been read yet
    const typing = isSheet() && start?.matches('input, select, textarea')
    ;(typing || !start ? panel.current : start).focus()

    function onKey(event) {
      if (event.key === 'Escape' && !event.defaultPrevented) { // a control inside may use Escape itself
        event.preventDefault()
        closeRef.current()
      } else if (event.key === 'Tab') {
        const items = focusables()
        if (!items.length) return
        const first = items[0]
        const last = items[items.length - 1]
        if (event.shiftKey && [first, panel.current].includes(document.activeElement)) {
          event.preventDefault()
          last.focus()
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault()
          first.focus()
        }
      }
    }
    document.addEventListener('keydown', onKey)
    const unlock = lockScroll()
    return () => {
      document.removeEventListener('keydown', onKey)
      unlock()
      opener?.focus?.()
    }
  }, [])

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 backdrop-blur-md sm:items-center sm:p-4" onMouseDown={onClose}>
      <div ref={sheet} className="sheet" onMouseDown={(e) => e.stopPropagation()}>
        <div
          ref={panel}
          role="dialog"
          aria-modal="true"
          aria-labelledby={titleId}
          tabIndex={-1}
          className="continuous max-h-[90dvh] overflow-y-auto overscroll-contain rounded-xl bg-surface p-5 shadow-lift max-sm:rounded-b-none max-sm:pt-0 max-sm:pb-[max(1.25rem,env(safe-area-inset-bottom))] sm:p-7"
        >
          <div className="max-sm:-mx-5 max-sm:touch-none max-sm:select-none max-sm:px-5 max-sm:pt-2" onPointerDown={(e) => startSheetDrag(e, sheet.current, () => closeRef.current())}>
            <div aria-hidden="true" className="mx-auto mb-4 h-1 w-10 rounded-full bg-slate-300 sm:hidden" />
            <h2 id={titleId} className="section-title pb-4">{title}</h2>
          </div>
          {children}
        </div>
      </div>
    </div>
  )
}
