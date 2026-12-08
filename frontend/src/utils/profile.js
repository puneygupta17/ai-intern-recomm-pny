/** Profile checklist (wireframe §8.4), in the order a new student should fill it in. */
export function completeness(profile) {
  const items = [
    ['Add your skills', profile.completeness.has_skills],
    ['Choose your interests', profile.completeness.has_interests],
    ['Add your degree, branch and year', profile.completeness.has_education],
    ['Add your CGPA', profile.cgpa != null],
    ['Upload your resume', profile.resume != null],
  ]
  const done = items.filter(([, ok]) => ok).length
  return { percent: Math.round((done / items.length) * 100), next: items.find(([, ok]) => !ok)?.[0] ?? null }
}
