/** Two icons in one place. When `on` changes, one fades out and blurs while the other becomes sharp (icon-swap in index.css). */
export default function IconSwap({ on, whenOn, whenOff }) {
  return (
    <span className="icon-swap" data-on={on} aria-hidden="true">
      <span>{whenOff}</span>
      <span>{whenOn}</span>
    </span>
  )
}
