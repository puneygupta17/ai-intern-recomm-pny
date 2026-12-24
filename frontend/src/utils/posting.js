/**
 * Client-side checks for the posting form, mirroring the API rules (design §6.4 InternshipCreate), so the
 * recruiter sees problems before submitting. The server validates again; these are a convenience.
 */
export function validatePosting(form, today) {
  const errors = []
  if (form.title.trim().length < 3) errors.push('Title needs at least 3 characters.')
  if (form.description.trim().length < 50) errors.push('Description needs at least 50 characters.')
  if (!form.category_id) errors.push('Choose a category.')
  if (form.work_mode !== 'remote' && !form.city_id) errors.push('Choose an Indian city (or make the internship remote within India).')
  if (form.stipend_monthly === '' || Number(form.stipend_monthly) < 0) errors.push('Stipend must be 0 or more.')
  if (!form.start_date) errors.push('Choose a start date.')
  if (!form.deadline) errors.push('Choose an application deadline.')
  if (form.start_date && form.deadline && form.deadline > form.start_date) errors.push('The deadline must be on or before the start date.')
  if (form.deadline && today && form.deadline < today) errors.push('The deadline cannot be in the past.')
  if (form.required.length === 0) errors.push('Add at least one required skill.')
  if (form.min_cgpa !== '' && (Number(form.min_cgpa) < 0 || Number(form.min_cgpa) > 10)) errors.push('Minimum CGPA must be between 0 and 10.')
  return errors
}

/** Form state → API body (InternshipCreate). */
export function toPayload(form) {
  return {
    title: form.title.trim(),
    description: form.description.trim(),
    category_id: Number(form.category_id),
    work_mode: form.work_mode,
    city_id: form.city_id ? Number(form.city_id) : null,
    stipend_monthly: Number(form.stipend_monthly),
    duration_months: Number(form.duration_months),
    openings: Number(form.openings),
    start_date: form.start_date,
    deadline: form.deadline,
    min_cgpa: form.min_cgpa === '' ? null : Number(form.min_cgpa),
    required_skill_ids: form.required.map((s) => s.id),
    preferred_skill_ids: form.preferred.map((s) => s.id),
    eligible_degree_ids: form.eligible_degree_ids,
    eligible_branch_ids: form.eligible_branch_ids,
    eligible_years: form.eligible_years,
  }
}

/** API posting (InternshipDetail) → form state. */
export function fromPosting(p) {
  return {
    title: p.title, description: p.description, category_id: String(p.category.id), work_mode: p.work_mode,
    city_id: p.city ? String(p.city.id) : '', stipend_monthly: String(p.stipend_monthly),
    duration_months: String(p.duration_months), openings: String(p.openings), start_date: p.start_date,
    deadline: p.deadline, min_cgpa: p.min_cgpa == null ? '' : String(p.min_cgpa),
    required: p.required_skills, preferred: p.preferred_skills,
    eligible_degree_ids: p.eligible_degrees.map((d) => d.id), eligible_branch_ids: p.eligible_branches.map((b) => b.id),
    eligible_years: p.eligible_years,
  }
}

export const EMPTY_POSTING = {
  title: '', description: '', category_id: '', work_mode: 'onsite', city_id: '', stipend_monthly: '',
  duration_months: '3', openings: '1', start_date: '', deadline: '', min_cgpa: '', required: [], preferred: [],
  eligible_degree_ids: [], eligible_branch_ids: [], eligible_years: [],
}

/** Today's date as YYYY-MM-DD in the browser's time zone. */
export function todayIso() {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
