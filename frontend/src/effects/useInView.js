/** [ref, seen]: `seen` turns true once, when the element first comes within `margin` of the viewport. */
import { useEffect, useRef, useState } from 'react'

export function useInView(margin = '0px') {
  const ref = useRef(null)
  const [seen, setSeen] = useState(() => typeof IntersectionObserver === 'undefined')
  useEffect(() => {
    if (seen) return undefined
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) setSeen(true)
    }, { rootMargin: margin })
    observer.observe(ref.current)
    return () => observer.disconnect()
  }, [seen, margin])
  return [ref, seen]
}
