/** Pauses or resumes every decorative effect (WCAG 2.2.2). Hidden when the device already asks for less motion. */
import Icon from '../components/Icon.jsx'

import { useMotion } from './useMotion.js'

export default function MotionToggle({ showText = false, className = '' }) {
  const { motion, allowed, toggleMotion } = useMotion()
  if (!allowed) return null
  const label = motion ? 'Pause animations' : 'Play animations'
  return (
    <button type="button" className={`btn text-slate-600 hover:bg-slate-100 hover:text-slate-900 ${className}`}
      aria-label={label} title={label} onClick={toggleMotion}>
      <Icon name={motion ? 'pause' : 'play'} className="h-[18px] w-[18px]" />
      {showText && label}
    </button>
  )
}
