/**
 * Text whose digits roll like a counter when they change, and once when they first appear.
 * The real text is there for screen readers, copying and tests; the moving digits are drawn by CSS
 * (rolling-digit in index.css) and hidden from them. With reduced motion the digits change at once.
 */
export default function RollingNumber({ text }) {
  const chars = [...String(text)]
  return (
    <span className="relative whitespace-nowrap">
      <span className="sr-only">{text}</span>
      <span aria-hidden="true">
        {/* Keyed from the right, so that units stay units when a number gains a digit */}
        {chars.map((char, k) => (/\d/.test(char)
          ? <span key={chars.length - k} className="rolling-digit" data-char={char} style={{ '--digit': char }} />
          : <span key={chars.length - k} className="rolling-char" data-char={char} />))}
      </span>
    </span>
  )
}
