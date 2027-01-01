/**
 * Dialog that traps focus while open and closes on Escape (NFR-16, design §9.7).
 * Focus returns to the element that opened it.
 */
import { useEffect, useId, useRef } from 'react'

import { lockScroll } from '../utils/scrollLock.js'

const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'

export default function Modal({ title, onClose, children }) {
  const titleId = useId()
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
    ;(focusables()[0] || panel.current).focus()

    function onKey(event) {
      if (event.key === 'Escape' && !event.defaultPrevented) { // a control inside may use Escape itself
        event.preventDefault()
        closeRef.current()
      } else if (event.key === 'Tab') {
        const items = focusables()
        if (!items.length) return
        const first = items[0]
        const last = items[items.length - 1]
        if (event.shiftKey && document.activeElement === first) {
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
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-md" onMouseDown={onClose}>
      <div
        ref={panel}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        className="max-h-[90dvh] w-full max-w-lg overflow-y-auto overscroll-contain rounded-xl bg-surface p-5 sm:p-7 shadow-lift"
        onMouseDown={(e) => e.stopPropagation()}
      >
        <h2 id={titleId} className="section-title mb-4">
          {title}
        </h2>
        {children}
      </div>
    </div>
  )
}
