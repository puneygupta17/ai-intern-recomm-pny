/** Home page (wireframe §8.2): what the product does and how matching works, in words (no figures to back up). */
import { Link } from 'react-router'

import { CtaBand, FeatureGrid, SampleMatch, Section, Steps } from './public/PublicBits.jsx'

export default function Landing() {
  return (
    <>
      <section className="hero-glow relative overflow-hidden bg-section">
        <div className="container-page pb-20 pt-16 text-center sm:pb-28 sm:pt-24">
          <div>
            <p className="eyebrow">
              Explainable internship matching
            </p>
            <h1 className="mx-auto mt-3 max-w-4xl text-[2.5rem] font-semibold leading-[1.07] text-slate-900 sm:text-6xl sm:leading-[1.05]">
              Find internships you’re eligible for — and see why they fit.
            </h1>
            <p className="mx-auto mt-6 max-w-2xl text-xl leading-normal text-slate-600">
              Matches are ranked on your skills, your profile and your preferences, and every score comes with its reasons.
            </p>
            <div className="mt-8 flex flex-wrap justify-center gap-3">
              <Link to="/register?role=student" className="btn-primary btn-lg">Get started as a student</Link>
              <Link to="/register?role=recruiter" className="btn-secondary btn-lg">I’m hiring</Link>
            </div>
            <p className="mt-4 text-sm text-slate-500">Free to use · Demo data is synthetic</p>
          </div>
          <div className="mt-14 sm:mt-16"><SampleMatch /></div>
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
            <h3 className="mt-1 text-2xl font-semibold">Spend time applying, not searching</h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-600">Ranked matches, a skill-gap list for what to learn next, saved roles and an application tracker.</p>
            <span className="mt-4 inline-block text-sm font-medium text-indigo-700 group-hover:underline">Explore student features →</span>
          </Link>
          <Link to="/recruiters" className="card card-hover group block">
            <p className="eyebrow">For recruiters</p>
            <h3 className="mt-1 text-2xl font-semibold">Review the best-fit applicants first</h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-600">Post an internship, and see applicants ranked on skills and education, with the reasons for each rank.</p>
            <span className="mt-4 inline-block text-sm font-medium text-indigo-700 group-hover:underline">Explore recruiter features →</span>
          </Link>
        </div>
      </Section>
      <CtaBand />
    </>
  )
}
