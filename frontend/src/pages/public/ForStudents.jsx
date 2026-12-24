import HoverIndex from '../../effects/HoverIndex.jsx'

import FeatureArt from './FeatureArt.jsx'
import { CtaBand, PageHero, Section } from './PublicBits.jsx'

// [picture, title, text]
const FEATURES = [
  ['recommendations', 'Recommendations', 'A ranked list with a score breakdown and “why this fits” on every card. Dismiss what you don’t want.'],
  ['resume', 'Resume upload', 'Upload a PDF and review the skills we detect. You confirm before anything is saved.'],
  ['gap', 'Skill-gap list', 'See which missing skills show up across your top matches, so you know what to learn first.'],
  ['search', 'Search and filters', 'Browse every listed internship in India by category, location and mode. Ineligible roles are labelled, not hidden.'],
  ['saved', 'Saved roles', 'Keep a shortlist and come back before the deadline.'],
  ['tracker', 'Application tracker', 'Follow each application from applied to selected. Withdraw any time before you are shortlisted.'],
].map(([art, title, text]) => ({ title, text, art: <FeatureArt name={art} /> }))

export default function ForStudents() {
  return (
    <>
      <PageHero eyebrow="For students" title="Know where you stand before you apply">
        Ranked matches from internships in India, with reasons, the skills to learn next, and one place to track every application.
      </PageHero>
      <Section tone="tint" title="Everything you need to land the role">
        <HoverIndex items={FEATURES} />
      </Section>
      <CtaBand title="Start with your profile" text="Add a few skills to see which internships in India fit you." />
    </>
  )
}
