/** Stops the page behind a dialog or menu from scrolling. Counts its users, so the last one to close unlocks. */
let locks = 0

export function lockScroll() {
  locks += 1
  document.documentElement.style.overflow = 'hidden'
  return () => {
    locks -= 1
    if (locks === 0) document.documentElement.style.overflow = ''
  }
}
