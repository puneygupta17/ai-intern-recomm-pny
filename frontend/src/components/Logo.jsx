/** The brand: the ampersand mark (public/favicon.svg, also the tab icon) plus the wordmark. */
export default function Logo({ compact = false, large = false }) {
  return (
    <span className="flex items-center gap-2.5">
      <img src="/favicon.svg" alt="" className={large ? 'h-10 w-10' : 'h-8 w-8'} />
      {!compact && (
        <span className={`tracking-tight text-slate-900 ${large ? 'text-xl' : 'text-[1.0625rem]'}`}>
          <span className="font-medium">intern</span>
          <span className="font-semibold text-indigo-700">&amp;</span>
          <span className="font-bold">INTERN</span>
        </span>
      )}
    </span>
  )
}
