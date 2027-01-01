/**
 * Dragging a dialog that is shown as a sheet from the bottom (phones). Down follows the finger and closes it when
 * far or fast enough; up gives a little and springs back. Wider screens show a normal dialog, which does not move.
 */
const CLOSE_AT = 96 // px
const FAST = 0.8 // px per ms

/** Distance shown for a drag of `distance` past an edge: follows less and less, and never passes `limit`. */
export const rubberBand = (distance, limit = 48) => limit * (1 - 1 / (distance / limit + 1))

export const isSheet = () => Boolean(window.matchMedia?.('(width < 40rem)').matches)

/** Call on pointerdown. `sheet` is the element to move. */
export function startSheetDrag(event, sheet, onClose) {
  if (!isSheet() || !event.isPrimary) return
  const handle = event.currentTarget
  const startY = event.clientY
  let last = { y: startY, at: event.timeStamp }
  let speed = 0
  handle.setPointerCapture?.(event.pointerId)
  sheet.style.transition = 'none'

  const move = (e) => {
    const dy = e.clientY - startY
    speed = (e.clientY - last.y) / Math.max(1, e.timeStamp - last.at)
    last = { y: e.clientY, at: e.timeStamp }
    sheet.style.translate = `0 ${dy > 0 ? dy : -rubberBand(-dy)}px`
  }
  const end = (e) => {
    handle.removeEventListener('pointermove', move)
    handle.removeEventListener('pointerup', end)
    handle.removeEventListener('pointercancel', end)
    const dy = last.y - startY
    sheet.style.transition = ''
    if (e.type === 'pointerup' && (dy > CLOSE_AT || (dy > 8 && speed > FAST))) onClose()
    // Also after closing: a caller may keep the dialog open
    sheet.style.translate = ''
  }
  handle.addEventListener('pointermove', move)
  handle.addEventListener('pointerup', end)
  handle.addEventListener('pointercancel', end)
}
