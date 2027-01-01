import { useEffect, useRef } from 'react'
import { scrollToTop } from '../utils/scroll'

export default function Pagination({ page, size, total, onChange }) {
  const pages = Math.max(1, Math.ceil(total / size))
  const changeRef = useRef(onChange)
  useEffect(() => {
    changeRef.current = onChange
  })
  // The last row of the last page is gone (closed, moved out of the filter): show the page that is now last.
  useEffect(() => {
    if (total > 0 && page > pages) changeRef.current(pages)
  }, [page, pages, total])
  if (pages <= 1) return null
  function go(next) {
    onChange(next)
    scrollToTop()
  }
  return (
    <nav aria-label="Pagination" className="mt-6 flex items-center justify-center gap-3 text-sm">
      <button type="button" className="btn-secondary" disabled={page <= 1} onClick={() => go(page - 1)}>
        Previous
      </button>
      <span aria-live="polite">
        Page {page} of {pages}
      </span>
      <button type="button" className="btn-secondary" disabled={page >= pages} onClick={() => go(page + 1)}>
        Next
      </button>
    </nav>
  )
}
