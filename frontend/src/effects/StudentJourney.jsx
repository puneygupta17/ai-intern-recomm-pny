/**
 * The three steps next to a 3D student who acts them out as the page scrolls. three.js is downloaded only
 * when the section comes near the viewport. With motion off, or without WebGL, `fallback` is shown instead.
 */
import { useEffect, useRef, useState } from 'react'

import { useTheme } from '../hooks/useTheme.js'

import { useInView } from './useInView.js'
import { useMotion } from './useMotion.js'

export default function StudentJourney({ items, fallback }) {
  const { motion } = useMotion()
  const [failed, setFailed] = useState(false)
  if (!motion || failed) return fallback
  return <Journey items={items} onFail={() => setFailed(true)} />
}

function Journey({ items, onFail }) {
  const { theme } = useTheme()
  const [root, near] = useInView('600px 0px')
  const canvas = useRef(null)
  const fail = useRef(onFail)

  useEffect(() => {
    if (!near) return undefined
    let scene = null
    let cancelled = false
    let resizer = null
    let watcher = null
    const element = canvas.current
    // 0 when the first step is centred in the window, 1 when the last one is
    const steps = root.current.querySelectorAll('li')
    const middle = (node) => { const b = node.getBoundingClientRect(); return b.top + b.height / 2 }
    function getProgress() {
      const first = middle(steps[0])
      const travel = middle(steps[steps.length - 1]) - first
      return Math.min(1, Math.max(0, (window.innerHeight / 2 - first) / travel))
    }

    import('./studentScene.js').then(({ createStudentScene }) => {
      if (cancelled) return
      scene = createStudentScene(element, { getProgress, dark: theme === 'dark' })
      resizer = new ResizeObserver(() => scene.resize())
      resizer.observe(element)
      watcher = new IntersectionObserver(([entry]) => (entry.isIntersecting ? scene.play() : scene.pause()))
      watcher.observe(element)
    }).catch(() => { if (!cancelled) fail.current() })

    return () => {
      cancelled = true
      resizer?.disconnect()
      watcher?.disconnect()
      scene?.dispose()
    }
  }, [near, theme, root])

  return (
    // Below lg: the scene sticks above the text; on a phone held sideways there is no room for that, so it goes beside it
    <div ref={root} className="grid max-lg:landscape:grid-cols-2 max-lg:landscape:gap-8 lg:grid-cols-[1.25fr_1fr] lg:gap-12">
      <div className="sticky top-18 z-10 h-[42svh] self-start bg-slate-50 max-lg:portrait:-mx-5 sm:max-lg:portrait:-mx-8 max-lg:landscape:h-[calc(100svh-5rem)] max-lg:landscape:bg-transparent lg:top-24 lg:h-[calc(100vh-8rem)] lg:bg-transparent">
        <canvas key={theme} ref={canvas} role="img" className="block h-full w-full"
          aria-label="A 3D student at a desk: first adding skills on a laptop, then looking at ranked internships, then celebrating a sent application." />
      </div>
      <ol>
        {items.map(([title, text], n) => (
          <li key={title} className="flex min-h-[60svh] items-end max-lg:landscape:min-h-[85svh] max-lg:landscape:items-center lg:min-h-[85vh] lg:items-center">
            <div>
              <span className="block text-5xl font-semibold text-indigo-700 sm:text-6xl">{n + 1}</span>
              <h3 className="mt-4 text-3xl font-semibold text-slate-900 sm:text-4xl">{title}</h3>
              <p className="mt-3 max-w-md text-lg leading-relaxed text-slate-600">{text}</p>
            </div>
          </li>
        ))}
      </ol>
    </div>
  )
}
