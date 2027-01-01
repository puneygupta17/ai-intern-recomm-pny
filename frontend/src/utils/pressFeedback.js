/**
 * Keeps the pressed look of a button on screen after a light tap. Tap-to-click on a trackpad sends the press and
 * the release almost together, so `:active` alone ends before it can be seen. `data-pressed` stays for a moment
 * after every press; the `pressed:` variant in index.css covers both. A longer press is still held by `:active`.
 */
export const PRESS_MS = 160

export function startPressFeedback(root = document) {
  const timers = new Map()
  const onPress = (event) => {
    const button = event.target.closest?.('button, a')
    if (!button || button.disabled || event.button > 0) return // the right and middle buttons do not press it
    clearTimeout(timers.get(button))
    button.setAttribute('data-pressed', '')
    timers.set(button, setTimeout(() => { button.removeAttribute('data-pressed'); timers.delete(button) }, PRESS_MS))
  }
  root.addEventListener('pointerdown', onPress)
  return () => root.removeEventListener('pointerdown', onPress)
}
