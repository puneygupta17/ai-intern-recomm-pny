/**
 * Image stack intro: field posters drop onto a pile, then the pile fans out behind the content (the
 * match summary card). CSS only (effects.css); with motion off the posters are simply shown fanned out.
 */
import FieldArt from './FieldArt.jsx'
import { FIELDS } from './fields.js'

// [field, fan position from -2 to 2]; the last one lands on top
const STACK = [['design', -2], ['cloud', 2], ['ml', -1], ['analytics', 1], ['web', 0]]

export default function ImageStackIntro({ children }) {
  return (
    <div className="stack-intro relative grid place-items-center py-6">
      {STACK.map(([key, slot], n) => {
        const field = FIELDS.find((f) => f.key === key)
        return (
          <div key={key} aria-hidden="true" className="stack-fan" style={{ '--slot': slot, '--depth': Math.abs(slot) }}>
            <div className="stack-drop" style={{ '--n': n }}>
              <FieldArt field={field} className="block aspect-[3/4] w-full" />
              <span className="absolute inset-x-0 bottom-0 bg-black/35 px-4 py-3 text-left text-sm font-medium text-white">{field.name}</span>
            </div>
          </div>
        )
      })}
      <div className="stack-drop relative w-full" style={{ '--n': STACK.length }}>{children}</div>
    </div>
  )
}
