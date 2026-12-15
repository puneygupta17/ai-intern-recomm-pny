/** Home page (wireframe §8.2): what the product does and how matching works, in words (no figures to back up). */
import { Link } from 'react-router'

import { CtaBand, FeatureGrid, SampleMatch, Section, Steps } from './public/PublicBits.jsx'

export default function Landing() {
  return (
    <>
      <section className="relative overflow-hidden bg-white">
        <div aria-hidden="true" className="pointer-events-none absolute inset-0 bg-[radial-gradient(50%_50%_at_75%_10%,var(--color-indigo-100),transparent),radial-gradient(40%_40%_at_10%_0%,#e0f2fe,transparent)]" />
        <div className="container-page relative grid items-center gap-12 py-16 sm:py-24 lg:grid-cols-2">
          <div>
            <p className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-800">
              Explainable internship matching
            </p>
            <h1 className="mt-5 text-4xl font-semibold tracking-tight text-slate-900 sm:text-5xl lg:text-[3.4rem] lg:leading-[1.05]">
              Find internships you’re eligible for — and see why they fit.
            </h1>
            <p className="mt-5 max-w-xl text-lg leading-relaxed text-slate-600">
              Matches are ranked on your skills, your profile and your preferences, and every score comes with its reasons.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link to="/register?role=student" className="btn-primary btn-lg">Get started as a student</Link>
              <Link to="/register?role=recruiter" className="btn-secondary btn-lg">I’m hiring</Link>
            </div>
            <p className="mt-4 text-sm text-slate-500">Free to use · Demo data is synthetic</p>
          </div>
          <SampleMatch />
        </div>
      </section>

      <Section eyebrow="How it works" title="From profile to applied in three steps">
        <Steps
          items={[
            ['Build your profile', 'Add your education, skills and preferences, or upload a PDF resume and confirm the skills we find.'],
            ['Get ranked matches', 'See internships you are eligible for, each with a match score and the reasons behind it.'],
            ['Close the gap and apply', 'See which skills you are missing for each role, and apply in one step.'],
          ]}
        />
        <p className="mt-8 text-center"><Link to="/how-it-works" className="btn-link">See how matching works →</Link></p>
      </Section>

      <Section tone="tint" eyebrow="Why it’s different" title="Built to be understood, not just trusted">
        <FeatureGrid
          items={[
            ['eye', 'Every score explained', 'Each card shows how skills, profile similarity, preferences and peer activity contributed, as text and as a bar.'],
            ['target', 'Only roles you can apply for', 'Closed, expired or ineligible internships are never recommended. In search they are labelled with the reason.'],
            ['lock', 'Fair by construction', 'Names, gender, religion, caste and photos are never used to rank candidates. Recruiters see skills, education and similarity only.'],
          ]}
        />
      </Section>

      <Section eyebrow="Two sides" title="One platform for students and recruiters">
        <div className="grid gap-5 md:grid-cols-2">
          <Link to="/students" className="card card-hover group block">
            <p className="eyebrow">For students</p>
            <h3 className="mt-2 text-xl font-semibold">Spend time applying, not searching</h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-600">Ranked matches, a skill-gap list for what to learn next, saved roles and an application tracker.</p>
            <span className="mt-4 inline-block text-sm font-medium text-indigo-700 group-hover:underline">Explore student features →</span>
          </Link>
          <Link to="/recruiters" className="card card-hover group block">
            <p className="eyebrow">For recruiters</p>
            <h3 className="mt-2 text-xl font-semibold">Review the best-fit applicants first</h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-600">Post an internship, and see applicants ranked on skills and education, with the reasons for each rank.</p>
            <span className="mt-4 inline-block text-sm font-medium text-indigo-700 group-hover:underline">Explore recruiter features →</span>
          </Link>
        </div>
      </Section>
      <CtaBand />
    </>
  )
}
