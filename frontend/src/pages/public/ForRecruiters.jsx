import { CtaBand, FeatureGrid, PageHero, Section } from './PublicBits.jsx'

export default function ForRecruiters() {
  return (
    <>
      <PageHero eyebrow="For recruiters" title="See the best-fit applicants first">
        Post an internship, and review applicants ranked on skills, education and profile similarity.
      </PageHero>
      <Section tone="tint" title="Hiring, without the spreadsheet">
        <FeatureGrid
          items={[
            ['building', 'Company profile', 'Introduce your company once. An administrator verifies recruiter accounts before postings go live.'],
            ['plus', 'Simple posting form', 'Describe the role, required skills, eligibility and deadline. Edits do not need re-approval.'],
            ['layers', 'Ranked applicants', 'Each applicant shows matched and missing skills and the reasons for their rank.'],
            ['briefcase', 'Status pipeline', 'Move applicants through under review, shortlisted, selected or rejected, with an optional note.'],
            ['lock', 'Fair ranking', 'Name, gender, religion, caste and photo are never used to rank applicants.'],
            ['eye', 'Transparent by default', 'No hidden scores: the same breakdown is shown to you and to the student.'],
          ]}
        />
      </Section>
      <CtaBand title="Post your first internship" text="Create a recruiter account and set up your company profile." />
    </>
  )
}
