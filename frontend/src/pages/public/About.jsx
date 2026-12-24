/** About and FAQ. Answers state design decisions from the SRS, not performance claims. */
import { Link } from 'react-router'

import { PageHero } from './PublicBits.jsx'

const FAQ = [
  ['Which internships are listed?', 'Only internships in India: the posting names a place in India, or it is remote and open to people in India. We do not list internships in other countries.'],
  ['Where do the internships come from?', 'From companies’ public job boards, from the Himalayas remote-job board (himalayas.app), and from recruiters who post here. You apply to a company job-board posting on the company’s own site, and to a Himalayas posting on Himalayas. Check the details there before you apply.'],
  ['Is this a commercial job portal?', 'No. It is a portfolio project, and it is not affiliated with the companies whose postings it lists or with Himalayas.'],
  ['What data is used to rank me?', 'Your skills, education, profile text, preferences and (once available) the activity of similar students.'],
  ['Are names, gender, religion, caste or photos used?', 'Never. They are not part of the data the recommender can read, and an automated test asserts this.'],
  ['Why can I see internships I’m not eligible for?', 'In search they are shown with the reason, so you know what to change. They are never recommended.'],
  ['Can I delete my account?', 'Yes. Deleting your account permanently removes your profile, resume data, saved roles and applications.'],
  ['Can I withdraw an application?', 'Yes, any time before a recruiter shortlists it.'],
]

export default function About() {
  return (
    <>
      <PageHero eyebrow="About" title="About and frequently asked questions">
        intern&amp;INTERN operates in India only. It is an explainable recommender for internships in India, built as a final-year style project with a documented design and a full test plan.
      </PageHero>
      <div className="container-page max-w-3xl py-16">
        <h2 className="text-3xl font-semibold tracking-tight">FAQ</h2>
        <div className="mt-6 divide-y divide-slate-200 rounded-xl bg-surface shadow-card">
          {FAQ.map(([q, a]) => (
            <details key={q} className="group px-6 py-4">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-4 pointer-coarse:-mx-6 pointer-coarse:-my-4 pointer-coarse:px-6 pointer-coarse:py-4 font-medium text-slate-900 focus-visible:outline-2 focus-visible:outline-indigo-600">
                {q}
                <span aria-hidden="true" className="text-slate-400 transition group-open:rotate-45">+</span>
              </summary>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">{a}</p>
            </details>
          ))}
        </div>
        <p className="mt-8 text-sm text-slate-600">
          More on data and fairness: <Link to="/privacy" className="tap-area font-medium text-indigo-700 hover:underline">Privacy & fairness</Link>.
        </p>
      </div>
    </>
  )
}
