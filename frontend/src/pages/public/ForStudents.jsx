import { CtaBand, FeatureGrid, PageHero, Section } from './PublicBits.jsx'

export default function ForStudents() {
  return (
    <>
      <PageHero eyebrow="For students" title="Know where you stand before you apply">
        Ranked matches with reasons, the skills to learn next, and one place to track every application.
      </PageHero>
      <Section tone="tint" title="Everything you need to land the role">
        <FeatureGrid
          items={[
            ['spark', 'Recommendations', 'A ranked list with a score breakdown and “why this fits” on every card. Dismiss what you don’t want.'],
            ['doc', 'Resume upload', 'Upload a PDF and review the skills we detect. You confirm before anything is saved.'],
            ['layers', 'Skill-gap list', 'See which missing skills show up across your top matches, so you know what to learn first.'],
            ['search', 'Search and filters', 'Browse all internships by category, location and mode. Ineligible roles are labelled, not hidden.'],
            ['bookmark', 'Saved roles', 'Keep a shortlist and come back before the deadline.'],
            ['briefcase', 'Application tracker', 'Follow each application from applied to selected. Withdraw any time before you are shortlisted.'],
          ]}
        />
      </Section>
      <CtaBand title="Start with your profile" text="Add a few skills and your first matches appear straight away." />
    </>
  )
}
