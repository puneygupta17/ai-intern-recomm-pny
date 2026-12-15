/** About and FAQ. Answers state design decisions from the SRS, not performance claims. */
import { Link } from 'react-router'

import { PageHero } from './PublicBits.jsx'

const FAQ = [
  ['Is this a real hiring platform?', 'No. It is a portfolio project. The demo accounts and internships are synthetic, and no real applications are processed.'],
  ['What data is used to rank me?', 'Your skills, education, profile text and (once available) the activity of similar students. Preferences are shown but do not score.'],
  ['Are names, gender, religion, caste or photos used?', 'Never. They are not part of the data the recommender can read, and an automated test asserts this.'],
  ['Why can I see internships I’m not eligible for?', 'In search they are shown with the reason, so you know what to change. They are never recommended.'],
  ['Can I delete my account?', 'Yes. Deleting your account permanently removes your profile, resume data, saved roles and applications.'],
  ['Can I withdraw an application?', 'Yes, any time before a recruiter shortlists it.'],
]

export default function About() {
  return (
    <>
      <PageHero eyebrow="About" title="About and frequently asked questions">
        An explainable recommender for internships, built as a final-year style project with a documented design and a full test plan.
      </PageHero>
      <div className="container-page max-w-3xl py-16">
        <h2 className="text-2xl font-semibold tracking-tight">FAQ</h2>
        <div className="mt-6 divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white shadow-card">
          {FAQ.map(([q, a]) => (
            <details key={q} className="group px-6 py-4">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-medium text-slate-900 focus-visible:outline-2 focus-visible:outline-indigo-600">
                {q}
                <span aria-hidden="true" className="text-slate-400 transition group-open:rotate-45">+</span>
              </summary>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">{a}</p>
            </details>
          ))}
        </div>
        <p className="mt-8 text-sm text-slate-600">
          More on data and fairness: <Link to="/privacy" className="font-medium text-indigo-700 hover:underline">Privacy & fairness</Link>.
        </p>
      </div>
    </>
  )
}
