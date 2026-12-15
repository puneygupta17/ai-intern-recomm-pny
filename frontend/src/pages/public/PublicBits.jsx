/** Shared pieces of the public pages. */
import { Link } from 'react-router'

import Icon from '../../components/Icon.jsx'

export function PageHero({ eyebrow, title, children }) {
  return (
    <section className="relative overflow-hidden border-b border-slate-200 bg-white">
      <div aria-hidden="true" className="pointer-events-none absolute inset-x-0 -top-24 h-72 bg-[radial-gradient(60%_60%_at_50%_0%,var(--color-indigo-100),transparent)]" />
      <div className="container-page relative py-16 text-center sm:py-20">
        <p className="eyebrow">{eyebrow}</p>
        <h1 className="mx-auto mt-3 max-w-3xl text-4xl font-semibold tracking-tight text-slate-900 sm:text-5xl">{title}</h1>
        {children && <p className="mx-auto mt-5 max-w-2xl text-lg leading-relaxed text-slate-600">{children}</p>}
      </div>
    </section>
  )
}

export function Section({ eyebrow, title, intro, children, tone = 'plain' }) {
  return (
    <section className={tone === 'tint' ? 'border-y border-slate-200 bg-white' : ''}>
      <div className="container-page py-16 sm:py-20">
        <div className="mx-auto max-w-2xl text-center">
          {eyebrow && <p className="eyebrow">{eyebrow}</p>}
          <h2 className="mt-2 text-3xl font-semibold tracking-tight text-slate-900">{title}</h2>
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
        <li key={title} className="card card-hover">
          <span className="grid h-10 w-10 place-items-center rounded-lg bg-indigo-50 text-indigo-700"><Icon name={icon} /></span>
          <h3 className="mt-4 font-semibold text-slate-900">{title}</h3>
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
        <li key={title} className="relative rounded-xl border border-slate-200 bg-white p-6 shadow-card">
          <span className="grid h-8 w-8 place-items-center rounded-full bg-indigo-600 text-sm font-semibold text-white">{n + 1}</span>
          <h3 className="mt-4 font-semibold text-slate-900">{title}</h3>
          <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{text}</p>
        </li>
      ))}
    </ol>
  )
}

export function CtaBand({ title = 'Ready to see your matches?', text = 'Create a free account in under a minute.' }) {
  return (
    <section className="container-page pb-20">
      <div className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-indigo-700 to-indigo-900 px-6 py-14 text-center text-white shadow-lift sm:px-12">
        <div aria-hidden="true" className="absolute -right-16 -top-16 h-56 w-56 rounded-full bg-white/10 blur-2xl" />
        <h2 className="relative text-3xl font-semibold tracking-tight">{title}</h2>
        <p className="relative mx-auto mt-3 max-w-xl text-indigo-100">{text}</p>
        <div className="relative mt-8 flex flex-wrap justify-center gap-3">
          <Link to="/register?role=student" className="btn btn-lg bg-white text-indigo-800 shadow-sm hover:bg-indigo-50">Get started as a student</Link>
          <Link to="/register?role=recruiter" className="btn btn-lg border border-white/30 text-white hover:bg-white/10">I’m hiring</Link>
        </div>
      </div>
    </section>
  )
}

/** A faux product card used in hero art. Static sample text only, no real data or metrics. */
export function SampleMatch() {
  const rows = [['Skills', 'w-[82%]', 'bg-indigo-600'], ['Profile similarity', 'w-[64%]', 'bg-sky-500'], ['Similar students', 'w-[48%]', 'bg-emerald-500']]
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
            <div className="h-2 rounded-full bg-slate-100"><div className={`h-2 rounded-full ${c} ${w}`} /></div>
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
