import PixelStorm from '../../effects/PixelStorm.jsx'

import { CtaBand, FeatureGrid, PageHero, Section } from './PublicBits.jsx'

export default function ForRecruiters() {
  return (
    <>
      <PageHero eyebrow="For recruiters" title="See the best-fit applicants first">
        Post an internship in India, and review applicants ranked on skills, education and profile similarity.
      </PageHero>
      <Section title="From a storm of applications to a ranked shortlist" intro="Every applicant is compared on the same signals, so the order explains itself.">
        <PixelStorm className="mx-auto h-72 max-w-4xl sm:h-96" />
      </Section>
      <Section tone="tint" title="Hiring, without the spreadsheet">
        <FeatureGrid
          items={[
            ['building', 'Company profile', 'Introduce your company once. An administrator verifies recruiter accounts before postings go live.'],
            ['plus', 'Simple posting form', 'Describe the role, its location in India, required skills, eligibility and deadline. Edits do not need re-approval.'],
            ['layers', 'Ranked applicants', 'Each applicant shows matched and missing skills and the reasons for their rank.'],
            ['briefcase', 'Status pipeline', 'Move applicants through under review, shortlisted, selected or rejected, with an optional note.'],
            ['lock', 'Fair ranking', 'Name, gender, religion, caste and photo are never used to rank applicants.'],
            ['eye', 'Transparent by default', 'No hidden scores: you see how much each signal added to an applicant’s match.'],
          ]}
        />
      </Section>
      <CtaBand title="Post your first internship" text="Create a recruiter account and set up your company profile." />
    </>
  )
}
