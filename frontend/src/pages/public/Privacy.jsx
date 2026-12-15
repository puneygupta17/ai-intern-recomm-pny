import { PageHero } from './PublicBits.jsx'

const POINTS = [
  ['What we store', 'Account details, your profile, skills, preferences, saved roles and applications. Passwords are hashed with Argon2.'],
  ['What ranking can see', 'A fixed list of fields: skills, education, profile text, preferences and activity. Name, email, gender, religion, caste, photo and raw resume text are excluded by design.'],
  ['Resumes', 'A PDF is read to suggest skills. You review and confirm them before they are saved.'],
  ['Deleting your data', 'Deleting your account hard-deletes your student data. There is no soft-delete.'],
]

export default function Privacy() {
  return (
    <>
      <PageHero eyebrow="Privacy & fairness" title="What we use, and what we never do" />
      <div className="container-page max-w-3xl space-y-4 py-16">
        {POINTS.map(([t, x]) => (
          <section key={t} className="card">
            <h2 className="section-title">{t}</h2>
            <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{x}</p>
          </section>
        ))}
      </div>
    </>
  )
}
