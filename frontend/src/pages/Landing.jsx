/** Home page (wireframe §8.2): what the product does and how matching works, in words (no figures to back up). */
import { Link } from 'react-router'

import ImageStackIntro from '../effects/ImageStackIntro.jsx'
import ObjectTrail from '../effects/ObjectTrail.jsx'
import StudentJourney from '../effects/StudentJourney.jsx'
import VideoTextMask from '../effects/VideoTextMask.jsx'

import FieldRolodex from './public/FieldRolodex.jsx'
import { CtaBand, FeatureGrid, MatchSummary, RegionNote, Section, Steps } from './public/PublicBits.jsx'

const STEPS = [
  ['Build your profile', 'Add your education, skills and preferences, or upload a PDF resume and confirm the skills we find.'],
  ['Get ranked matches', 'See internships in India that fit you, each with a match score and the reasons behind it.'],
  ['Close the gap and apply', 'See which skills you are missing for each role, then apply here or on the site that lists the role.'],
]

export default function Landing() {
  return (
    <>
      <section className="hero-glow relative overflow-hidden bg-section">
        <ObjectTrail />
        <div className="container-page relative pb-20 pt-16 text-center sm:pb-28 sm:pt-24">
          <div>
            <RegionNote />
            <p className="eyebrow mt-5">
              Explainable internship matching
            </p>
            <h1 className="mx-auto mt-3 max-w-4xl text-[2.5rem] font-semibold leading-[1.07] text-slate-900 sm:text-6xl sm:leading-[1.05]">
              Find internships in India, and see why they fit you.
            </h1>
            <p className="mx-auto mt-6 max-w-2xl text-xl leading-normal text-slate-600">
              Matches are ranked on your skills, your profile and your preferences, and every score comes with its reasons.
            </p>
            <div className="mt-8 flex flex-wrap justify-center gap-3">
              <Link to="/register?role=student" className="btn-primary btn-lg">Get started as a student</Link>
              <Link to="/register?role=recruiter" className="btn-secondary btn-lg">I’m hiring</Link>
            </div>
            <p className="mt-4 text-sm text-slate-500">Free to use</p>
          </div>
          <div className="mt-10 sm:mt-14"><ImageStackIntro><MatchSummary /></ImageStackIntro></div>
        </div>
      </section>

      <section className="bg-section pb-16 sm:pb-24">
        <div className="container-page text-center">
          <h2 className="sr-only">Your next internship</h2>
          <VideoTextMask lines={['YOUR NEXT', 'INTERNSHIP']} />
          <p className="mx-auto mt-8 max-w-xl text-xl text-slate-600">One profile, many fields, internships across India, and a clear reason behind every match.</p>
        </div>
      </section>

      <Section eyebrow="How it works" title="From profile to applied in three steps">
        <StudentJourney items={STEPS} fallback={<Steps items={STEPS} />} />
        <p className="mt-8 text-center"><Link to="/how-it-works" className="btn-link">See how matching works →</Link></p>
      </Section>

      <Section tone="tint" eyebrow="Why it’s different" title="Built to be understood, not just trusted">
        <FeatureGrid
          items={[
            ['eye', 'Every score explained', 'Each card shows how skills, profile similarity, preferences and peer activity contributed, as text and as a bar.'],
            ['target', 'Only roles you can apply for', 'Closed, expired or ineligible internships are never recommended. In search they are labelled with the reason.'],
            ['lock', 'Fair by construction', 'Names, gender, religion, caste and photos are never used to rank candidates. Recruiters see your name only after you apply to them.'],
          ]}
        />
      </Section>

      <Section eyebrow="Browse by field" title="Flip through where you could start"
        intro="Some of the fields we sort internships in India into, with typical roles. What is open in each field changes over time.">
        <FieldRolodex />
      </Section>

      <Section tone="tint" eyebrow="Two sides" title="One platform for students and recruiters">
        <div className="grid gap-5 md:grid-cols-2">
          <Link to="/students" className="card card-hover group block">
            <p className="eyebrow">For students</p>
            <h3 className="mt-1 text-2xl font-semibold">Spend time applying, not searching</h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-600">Ranked matches, a skill-gap list for what to learn next, saved roles and an application tracker.</p>
            <span className="mt-4 inline-block text-sm font-medium text-indigo-700 group-hover:underline">Explore student features →</span>
          </Link>
          <Link to="/recruiters" className="card card-hover group block">
            <p className="eyebrow">For recruiters</p>
            <h3 className="mt-1 text-2xl font-semibold">Review the <span className="whitespace-nowrap">best-fit</span> applicants first</h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-600">Post an internship in India, and see applicants ranked on skills and education, with the reasons for each rank.</p>
            <span className="mt-4 inline-block text-sm font-medium text-indigo-700 group-hover:underline">Explore recruiter features →</span>
          </Link>
        </div>
      </Section>
      <CtaBand />
    </>
  )
}
