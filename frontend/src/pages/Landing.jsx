/** Wireframe §8.2: what the product does and how matching works, in words (no figures to back up). */
import { Link } from 'react-router'

const STEPS = [
  ['Build your profile', 'Add your education, skills and preferences, or upload a PDF resume and confirm the skills we find.'],
  ['Get ranked matches', 'See internships you are eligible for, each with a match score and the reasons behind it.'],
  ['Close the gap and apply', 'See which skills you are missing for each role, and apply in one step.'],
]

export default function Landing() {
  return (
    <div className="py-6 sm:py-12">
      <section className="mx-auto max-w-3xl text-center">
        <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">
          Find internships you’re eligible for — and see why they fit.
        </h1>
        <p className="mt-4 text-slate-600">
          Matches are ranked on your skills, your profile and your preferences, and every score comes with its reasons.
        </p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <Link to="/register?role=student" className="btn-primary">Get started as a student</Link>
          <Link to="/register?role=recruiter" className="btn-secondary">I’m hiring</Link>
        </div>
      </section>

      <ol className="mx-auto mt-12 grid max-w-5xl gap-4 sm:grid-cols-3">
        {STEPS.map(([title, text], n) => (
          <li key={title} className="card">
            <p className="text-sm font-semibold text-indigo-700">Step {n + 1}</p>
            <h2 className="mt-1 font-semibold">{title}</h2>
            <p className="mt-1 text-sm text-slate-600">{text}</p>
          </li>
        ))}
      </ol>

      <section className="card mx-auto mt-10 max-w-3xl" aria-labelledby="how">
        <h2 id="how" className="section-title">How matching works</h2>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-700">
          <li>Internships you can’t apply for (closed, past the deadline, or outside the eligibility rules) are never recommended.</li>
          <li>The score combines profile similarity, skill match, your preferences and, once you have some activity, what similar students engaged with. Each card shows how much each part contributed.</li>
          <li>Recruiters see applicants ranked on skills, education and profile similarity only. Names, gender, religion, caste and photos are never used for ranking.</li>
        </ul>
      </section>
    </div>
  )
}
