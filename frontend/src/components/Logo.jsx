/** The product mark: a dark rounded square with a path-to-target glyph, plus the wordmark. */
export default function Logo({ compact = false, large = false }) {
  return (
    <span className="flex items-center gap-2.5">
      <span aria-hidden="true" className={`grid place-items-center rounded-[0.5rem] bg-slate-900 text-surface ${large ? 'h-9 w-9' : 'h-7 w-7'}`}>
        <svg viewBox="0 0 24 24" className={large ? 'h-5 w-5' : 'h-4 w-4'} fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M4 17l5-5 4 4 7-8" />
          <path d="M15 8h5v5" />
        </svg>
      </span>
      {!compact && <span className={`font-semibold tracking-tight text-slate-900 ${large ? 'text-xl' : 'text-[15px]'}`}>intern&amp;INTERN</span>}
    </span>
  )
}
