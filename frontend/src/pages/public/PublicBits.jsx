/** Shared pieces of the public pages. */
import { Link } from 'react-router'

import Icon from '../../components/Icon.jsx'
import ElasticText from '../../effects/ElasticText.jsx'

export function PageHero({ eyebrow, title, children }) {
  return (
    <section className="hero-glow bg-section">
      <div className="container-page py-16 text-center sm:py-24">
        <p className="eyebrow">{eyebrow}</p>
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

export function CtaBand({ title = 'Ready to see your matches?', text = 'Create a free account in under a minute.' }) {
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

/** A faux product card used in hero art. Static sample text only, no real data or metrics. */
export function SampleMatch() {
  const rows = [['Skills', 'w-[82%]', 'bg-bar'], ['Profile similarity', 'w-[64%]', 'bg-sky-500'], ['Similar students', 'w-[48%]', 'bg-emerald-500']]
  return (
    <div className="card mx-auto w-full max-w-md text-left shadow-lift" aria-hidden="true">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="font-semibold text-slate-900">Data Analyst Intern</p>
          <p className="text-sm text-slate-600">Example Co. · Remote · 3 months</p>
        </div>
        <span className="rounded-full bg-indigo-50 px-3 py-1 text-sm font-semibold text-indigo-800">Sample</span>
      </div>
      <div className="mt-5 space-y-3">
        {rows.map(([name, w, c]) => (
          <div key={name}>
            <p className="mb-1 flex justify-between text-xs text-slate-600"><span>{name}</span></p>
            <div className="h-2 rounded-full bg-slate-100"><div className={`bar-fill h-2 rounded-full ${c} ${w}`} /></div>
          </div>
        ))}
      </div>
      <div className="mt-5 flex flex-wrap gap-1.5 text-xs font-medium">
        {['✓ Python', '✓ SQL'].map((s) => <span key={s} className="rounded-full border border-green-200 bg-green-50 px-2.5 py-0.5 text-green-800">{s}</span>)}
        <span className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-amber-900">✗ Tableau</span>
      </div>
    </div>
  )
}
