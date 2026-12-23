/** Button that switches between light and dark mode. `showText` adds a visible label (sidebar). */
import { useTheme } from '../hooks/useTheme.js'

import Icon from './Icon.jsx'

export default function ThemeToggle({ showText = false, className = '' }) {
  const { theme, toggleTheme } = useTheme()
  const other = theme === 'dark' ? 'light' : 'dark'
  return (
    <button type="button" className={`btn text-slate-600 hover:bg-slate-100 hover:text-slate-900 ${className}`}
      aria-label={`Switch to ${other} mode`} title={`Switch to ${other} mode`} onClick={toggleTheme}>
      <Icon name={other === 'dark' ? 'moon' : 'sun'} className="h-[18px] w-[18px]" />
      {showText && (other === 'dark' ? 'Dark mode' : 'Light mode')}
    </button>
  )
}
