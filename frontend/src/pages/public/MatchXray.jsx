/** The sample match card under an x-ray lens: outside, what a student sees; inside, where each part comes from. */
import XrayCard from '../../effects/XrayCard.jsx'

// [label, bar width, bar colour, what is behind it]. Sample shapes only, no real scores.
const SIGNALS = [
  ['Skills', 'w-[82%]', 'bg-bar', 'Required skills compared with yours, aliases included'],
  ['Profile similarity', 'w-[64%]', 'bg-sky-500', 'Meaning of your profile text against the description'],
  ['Similar students', 'w-[48%]', 'bg-emerald-500', 'What students like you saved and applied to'],
  ['Your preferences', 'w-[70%]', 'bg-slate-400', 'Shown to you, not scored'],
]

function Outside() {
  return (
    <div className="flex h-full flex-col justify-between rounded-xl bg-surface p-6 shadow-lift sm:p-9">
      <div>
        <p className="text-xl font-semibold text-slate-900 sm:text-2xl">Data Analyst Intern</p>
        <p className="mt-1 text-slate-600">Example Co. · Remote · Sample</p>
      </div>
      {SIGNALS.map(([label, width, color]) => (
        <div key={label}>
          <p className="mb-2 text-sm text-slate-700">{label}</p>
          <div className="h-2.5 rounded-full bg-slate-100"><div className={`h-2.5 rounded-full ${width} ${color}`} /></div>
        </div>
      ))}
    </div>
  )
}

function Inside() {
  return (
    <div className="xray-grid flex h-full flex-col justify-between rounded-xl p-6 text-[#d6ecff] sm:p-9">
      <div>
        <p className="text-xl font-semibold sm:text-2xl">Eligibility checked first</p>
        <p className="mt-1 text-[#9fd0ff]">Open, before the deadline, and you qualify</p>
      </div>
      {SIGNALS.map(([label, width, , behind]) => (
        <div key={label}>
          <p className="mb-2 text-sm">{behind}</p>
          <div className="h-2.5 rounded-full border border-[#6cb4ff]/60"><div className={`h-full rounded-full border-r-2 border-white bg-[#6cb4ff]/25 ${width}`} /></div>
        </div>
      ))}
    </div>
  )
}

export default function MatchXray() {
  return (
    <XrayCard showLabel="Show what is inside" hideLabel="Show the card" inside={<Inside />}>
      <div className="h-[430px]"><Outside /></div>
    </XrayCard>
  )
}
