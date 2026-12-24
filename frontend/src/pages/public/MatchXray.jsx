/** The parts of a match score under an x-ray lens: outside, what a student sees; inside, where each part comes from. */
import XrayCard from '../../effects/XrayCard.jsx'

// [label, dot colour (as in ScoreBreakdown), what the student sees, what is behind it]
const SIGNALS = [
  ['Skills', 'bg-bar', 'The skills you have and the ones you are missing', 'The posting’s skills compared with yours, aliases included'],
  ['Profile similarity', 'bg-sky-500', 'How close the role is to your profile', 'Your profile text compared with the description'],
  ['Your preferences', 'bg-amber-500', 'Which of your preferences the role meets', 'City, work mode, stipend and duration'],
  ['Similar students', 'bg-emerald-500', 'Whether students like you were interested', 'What they viewed, saved and applied to, without names'],
]

function Outside() {
  return (
    <div className="flex h-full flex-col justify-between rounded-xl bg-surface p-6 shadow-lift sm:p-9">
      <div>
        <h3 className="text-xl font-semibold text-slate-900 sm:text-2xl">What you see on a match</h3>
        <p className="mt-1 text-slate-600">One score, split into four parts</p>
      </div>
      {SIGNALS.map(([label, color, seen]) => (
        <div key={label}>
          <p className="flex items-center gap-2 font-medium text-slate-900"><span className={`h-2.5 w-2.5 rounded-full ${color}`} />{label}</p>
          <p className="mt-1 text-sm text-slate-600">{seen}</p>
        </div>
      ))}
    </div>
  )
}

function Inside() {
  return (
    <div className="xray-grid flex h-full flex-col justify-between rounded-xl p-6 text-[#d6ecff] sm:p-9">
      <div>
        <h3 className="text-xl font-semibold sm:text-2xl">Eligibility checked first</h3>
        <p className="mt-1 text-[#9fd0ff]">In India, open and before any deadline</p>
      </div>
      {SIGNALS.map(([label, , , behind]) => (
        <div key={label}>
          <p className="flex items-center gap-2 font-medium"><span className="h-2.5 w-2.5 rounded-full border border-[#6cb4ff]" />{label}</p>
          <p className="mt-1 text-sm text-[#9fd0ff]">{behind}</p>
        </div>
      ))}
    </div>
  )
}

export default function MatchXray() {
  return (
    <XrayCard showLabel="Show what is inside" hideLabel="Show the card" inside={<Inside />}>
      <div className="h-[500px] sm:h-[430px]"><Outside /></div>
    </XrayCard>
  )
}
