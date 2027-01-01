/** Password field with an eye button that shows or hides what was typed. Takes the same props as <input>. */
import { useState } from 'react'

import Icon from './Icon.jsx'
import IconSwap from './IconSwap.jsx'

export default function PasswordInput({ id, ...props }) {
  const [visible, setVisible] = useState(false)
  const action = visible ? 'Hide password' : 'Show password'
  return (
    <div className="relative">
      <input {...props} id={id} type={visible ? 'text' : 'password'} className="input pr-12" autoCapitalize="none" autoCorrect="off" spellCheck={false} />
      <button type="button" aria-label={action} title={action} aria-controls={id} onClick={() => setVisible((v) => !v)}
        className="absolute inset-y-0 right-0 grid w-11 place-items-center rounded-md text-slate-500 transition hover:text-slate-900 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-indigo-600">
        <IconSwap on={visible} whenOff={<Icon name="eye" />} whenOn={<Icon name="eyeOff" />} />
      </button>
    </div>
  )
}
