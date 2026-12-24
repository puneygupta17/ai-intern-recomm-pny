/** How matching works, in words. No performance figures are quoted here. */
import MatchXray from './MatchXray.jsx'
import { CtaBand, FeatureGrid, PageHero, Section, Steps } from './PublicBits.jsx'

export default function HowItWorks() {
  return (
    <>
      <PageHero eyebrow="How it works" title="A ranking you can read">
        We match you with internships in India only. Matching combines a few signals. Each one is shown on every recommendation, so you can see what drove the score.
      </PageHero>
      <Section title="The journey">
        <Steps
          items={[
            ['1. Profile', 'Education, skills and preferences. Upload a PDF resume and we suggest skills to confirm; nothing is added without you.'],
            ['2. Eligibility filter', 'Every listed internship is in India or open to India. Closed, past-deadline and ineligible ones are removed before any scoring.'],
            ['3. Ranked matches', 'The remaining internships are scored and ordered, each with matched and missing skills.'],
          ]}
        />
      </Section>
      <Section eyebrow="Look inside" title="Hold a match up to the light" intro="Move over the card to see where each part of the score comes from.">
        <MatchXray />
      </Section>
      <Section tone="tint" eyebrow="The score" title="What goes into a match score">
        <FeatureGrid
          cols="md:grid-cols-2"
          items={[
            ['layers', 'Skill match', 'How many of the internship’s required skills you have, using a curated skill dictionary with aliases (for example “JS” and “JavaScript”).'],
            ['spark', 'Profile similarity', 'Your skills, education, interests and profile text are compared with the internship description, to catch relevance that a skill list misses.'],
            ['user', 'Similar students', 'Once you have some activity, what students like you saved and applied to nudges the ranking.'],
            ['target', 'Your preferences', 'Your preferred cities, work mode, stipend and duration count towards the score, and the ones a role meets are shown on it.'],
          ]}
        />
      </Section>
      <CtaBand />
    </>
  )
}
