/** Shared pieces of the public pages. */
import { Link } from 'react-router'

import Icon from '../../components/Icon.jsx'
import ScoreBreakdown from '../../components/ScoreBreakdown.jsx'
import SkillChips from '../../components/SkillChips.jsx'
import ElasticText from '../../effects/ElasticText.jsx'

/** Says which region the site covers. Shown at the top of every public page. */
export function RegionNote() {
  return <p className="mx-auto w-fit rounded-full bg-indigo-50 px-4 py-1.5 text-sm font-semibold text-indigo-800">Internships in India only</p>
}

export function PageHero({ eyebrow, title, children }) {
  return (
    <section className="hero-glow bg-section">
      <div className="container-page py-16 text-center sm:py-24">
        <RegionNote />
        <p className="eyebrow mt-5">{eyebrow}</p>
        <h1 className="mx-auto mt-2 max-w-3xl text-[2.5rem] font-semibold leading-[1.08] text-slate-900 sm:text-[3.5rem]">{title}</h1>
        {children && <p className="mx-auto mt-5 max-w-2xl text-xl leading-normal text-slate-600">{children}</p>}
      </div>
    </section>
  )
}

export function Section({ eyebrow, title, intro, children, tone = 'plain' }) {
  return (
    <section className={tone === 'tint' ? 'bg-section' : ''}>
      <div className="container-page py-16 sm:py-24">
        <div className="mx-auto max-w-2xl text-center">
          {eyebrow && <p className="eyebrow">{eyebrow}</p>}
          <h2 className="mt-1 text-3xl font-semibold leading-[1.1] text-slate-900 sm:text-5xl">{title}</h2>
          {intro && <p className="mt-3 text-slate-600">{intro}</p>}
        </div>
        <div className="mt-12">{children}</div>
      </div>
    </section>
  )
}

export function FeatureGrid({ items, cols = 'md:grid-cols-3' }) {
  return (
    <ul className={`grid gap-5 ${cols}`}>
      {items.map(([icon, title, text]) => (
        <li key={title} className="rounded-xl bg-tile p-7 dark-edge">
          <span className="grid h-12 w-12 place-items-center rounded-lg bg-indigo-50 text-indigo-700"><Icon name={icon} className="h-6 w-6" /></span>
          <h3 className="mt-5 text-xl font-semibold text-slate-900">{title}</h3>
          <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{text}</p>
        </li>
      ))}
    </ul>
  )
}

export function Steps({ items }) {
  return (
    <ol className="grid gap-5 md:grid-cols-3">
      {items.map(([title, text], n) => (
        <li key={title} className="rounded-xl bg-surface p-7 dark-edge">
          <span className="block text-4xl font-semibold text-indigo-700">{n + 1}</span>
          <h3 className="mt-5 text-xl font-semibold text-slate-900">{title}</h3>
          <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{text}</p>
        </li>
      ))}
    </ol>
  )
}

export function CtaBand({ title = 'Ready to see your matches?', text = 'Create a free account and add your skills.' }) {
  return (
    <section className="hero-glow bg-section">
      <div className="container-page py-20 text-center sm:py-28">
        <h2 className="text-3xl font-semibold leading-[1.1] text-slate-900 sm:text-5xl"><ElasticText>{title}</ElasticText></h2>
        <p className="mx-auto mt-4 max-w-xl text-xl text-slate-600">{text}</p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <Link to="/register?role=student" className="btn-primary btn-lg">Get started as a student</Link>
          <Link to="/register?role=recruiter" className="btn-secondary btn-lg">I’m hiring</Link>
        </div>
      </div>
    </section>
  )
}

// Made-up values for the example card: contributions of each part to a score (weight × value)
const EXAMPLE_SCORE = { skill: 0.07, semantic: 0.26, preference: 0.18, collaborative: 0.3 }
const EXAMPLE_HAVE = [{ id: 1, name: 'Python' }, { id: 2, name: 'SQL' }]
const EXAMPLE_MISSING = [{ id: 3, name: 'Docker' }]

function SummaryRow({ icon, tone, title, text, children }) {
  return (
    <li className="flex items-start gap-4 px-6 py-4 sm:px-7">
      <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-lg ${tone}`}><Icon name={icon} className="h-5 w-5" /></span>
      <div className="min-w-0 flex-1">
        <p className="font-semibold text-slate-900">{title}</p>
        <p className="text-sm text-slate-600">{text}</p>
        <div className="mt-2.5">{children}</div>
      </div>
    </li>
  )
}

/** The card in the landing page hero: what a match tells a student, each point with an example. It is not a listing. */
export function MatchSummary() {
  return (
    <div className="mx-auto w-full max-w-md overflow-hidden rounded-xl bg-surface text-left shadow-lift">
      <div className="summary-head flex items-center justify-between gap-3 px-6 py-5 text-white sm:px-7">
        <h2 className="text-xl font-semibold">What every match tells you</h2>
        <span className="shrink-0 rounded-full border border-white/60 px-2.5 py-0.5 text-xs font-medium">Example</span>
      </div>
      <ul className="divide-y divide-slate-200">
        <SummaryRow icon="target" tone="bg-indigo-100 text-indigo-800" title="Where it is" text="A place in India, or remote and open to India">
          <SkillChips label="Example location" skills={[{ id: 1, name: 'Pune (hybrid)' }]} />
        </SummaryRow>
        <SummaryRow icon="check" tone="bg-green-100 text-green-800" title="Whether you can apply" text="Checked against the eligibility rules, if the posting lists any">
          <SkillChips label="Example eligibility" variant="have" skills={[{ id: 1, name: 'You can apply' }]} />
        </SummaryRow>
        <SummaryRow icon="layers" tone="bg-amber-100 text-amber-900" title="Your skills against the role" text="The ones you have and the ones to learn">
          <div className="flex flex-wrap gap-1.5">
            <SkillChips label="Example skills you have" variant="have" skills={EXAMPLE_HAVE} />
            <SkillChips label="Example skills to learn" variant="missing" skills={EXAMPLE_MISSING} />
          </div>
        </SummaryRow>
        <SummaryRow icon="eye" tone="bg-violet-100 text-violet-800" title="Why it is ranked there" text="Every part of the score, in words">
          <ScoreBreakdown score={0.81} contributions={EXAMPLE_SCORE} />
        </SummaryRow>
      </ul>
    </div>
  )
}
