const VARIANTS = {
  have: 'border-transparent bg-green-50 text-green-800',
  missing: 'border-transparent bg-amber-50 text-amber-900',
  neutral: 'border-transparent bg-slate-100 text-slate-700',
}
const PREFIX = { have: '✓ ', missing: '✗ ', neutral: '' }

/** Skills as chips. "have"/"missing" also carry a ✓/✗ mark, so the meaning isn't colour alone (NFR-16). */
export default function SkillChips({ skills, variant = 'neutral', label }) {
  if (!skills?.length) return null
  return (
    <ul aria-label={label} className="flex flex-wrap gap-1.5">
      {skills.map((s) => (
        <li key={s.id} className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${VARIANTS[variant]}`}>
          {PREFIX[variant]}
          {s.name}
        </li>
      ))}
    </ul>
  )
}
