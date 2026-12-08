/** Test data shaped exactly like the API responses (checked against the running backend). Synthetic. */
export const skill = (id, name) => ({ id, name, skill_type: 'tool' })

export const internshipSummary = (over = {}) => ({
  id: 7, title: 'Backend Intern', company: { id: 3, name: 'Acme Labs' }, category: { id: 1, name: 'Software' },
  work_mode: 'onsite', city: { id: 2, name: 'Pune', state: 'Maharashtra' }, stipend_monthly: 15000,
  duration_months: 3, deadline: '2027-02-01', required_skills: [skill(1, 'Python'), skill(2, 'SQL')], ...over,
})

export const recommendation = (over = {}) => ({
  rank: 1, score: 0.72, score_percent: 72, internship: internshipSummary(), saved: false,
  explanation: {
    reasons: [{ component: 'skill', text: 'You have 1 of 2 required skills.', value: 0.5 }],
    matched_skills: [skill(1, 'Python')], missing_skills: [skill(2, 'SQL')], matched_preferences: [],
    components: { semantic: 0.8, skill: 0.5, preference: 0.4, collaborative: null },
    weights: { semantic: 0.4, skill: 0.6, preference: 0, collaborative: 0 },
    contributions: { semantic: 0.32, skill: 0.3 },
  },
  ...over,
})

export const application = (over = {}) => ({
  id: 11, internship: internshipSummary(), status: 'applied', cover_note: null, applied_at: '2027-01-05T10:00:00Z',
  history: [{ from_status: null, to_status: 'applied', changed_at: '2027-01-05T10:00:00Z', note: null }], ...over,
})

export const applicant = (over = {}) => ({
  application_id: 21, status: 'applied', applied_at: '2027-01-05T10:00:00Z',
  student: { id: 5, full_name: 'Test Student', email: 'student@demo.example', institution: 'Demo College',
    degree: { id: 1, name: 'B.Tech' }, branch: { id: 1, name: 'CSE' }, year_of_study: 3, cgpa: 8.1 },
  match: { score: 0.6, score_percent: 60, components: { semantic: 0.7, skill: 0.5, preference: null, collaborative: null },
    contributions: { semantic: 0.28, skill: 0.3 }, matched_skills: [skill(1, 'Python')], missing_skills: [skill(2, 'SQL')] },
  ...over,
})

export const page = (items, over = {}) => ({ items, total: items.length, page: 1, size: 20, ...over })

export const options = {
  degrees: [{ id: 1, name: 'B.Tech' }], branches: [{ id: 1, name: 'CSE' }], categories: [{ id: 1, name: 'Software' }],
  cities: [{ id: 2, name: 'Pune', state: 'Maharashtra' }], work_modes: ['onsite', 'remote', 'hybrid'],
}

export const users = {
  student: { id: 1, email: 's@demo.example', full_name: 'Stu Dent', role: 'student', is_active: true, approval_status: null },
  recruiter: { id: 2, email: 'r@demo.example', full_name: 'Rec Ruiter', role: 'recruiter', is_active: true, approval_status: 'approved' },
  admin: { id: 3, email: 'a@demo.example', full_name: 'Ad Min', role: 'admin', is_active: true, approval_status: null },
}
