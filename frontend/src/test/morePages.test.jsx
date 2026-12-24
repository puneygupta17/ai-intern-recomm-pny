/** Profile and resume (FR-S-03 to FR-S-07), registration (FR-S-01, FR-R-01), saved list (FR-S-12), admin users and skills (FR-A-04, FR-A-05). */
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import api from '../api/client.js'
import UsersTab from '../pages/admin/UsersTab.jsx'
import SkillAdminRow from '../components/SkillAdminRow.jsx'
import Register from '../pages/Register.jsx'
import Saved from '../pages/student/Saved.jsx'
import EducationSection from '../pages/student/profile/EducationSection.jsx'
import ResumeSection from '../pages/student/profile/ResumeSection.jsx'
import SkillsSection from '../pages/student/profile/SkillsSection.jsx'
import { internshipSummary, options, page, skill, users } from './fixtures.js'
import { routeGets } from './mockApi.js'
import { renderPage } from './render.jsx'

// vi.mock is hoisted above the imports, so the factory loads the helper itself.
vi.mock('../api/client.js', async (importOriginal) => (await import('./mockApi.js')).mockClient(importOriginal))

beforeEach(() => vi.clearAllMocks())

const profile = (over = {}) => ({
  institution: null, degree: null, branch: null, year_of_study: null, graduation_year: null, cgpa: null,
  skills: [], interests: [], preferred_cities: [], work_mode: 'any', min_stipend: null, preferred_duration_months: null,
  available_from: null, resume: null, completeness: { has_skills: false, has_interests: false, has_education: false }, ...over,
})

describe('Education (FR-S-03, BR-08)', () => {
  it('blocks a CGPA outside 0–10 and saves typed values as numbers', async () => {
    const onSaved = vi.fn()
    api.put.mockResolvedValue({ data: profile({ cgpa: 8.1 }) })
    renderPage(<EducationSection profile={profile()} options={options} onSaved={onSaved} />, { user: users.student })
    const cgpa = screen.getByLabelText('CGPA (out of 10)')
    await userEvent.type(cgpa, '10.5')
    expect(cgpa).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByRole('button', { name: 'Save education' })).toBeDisabled()
    await userEvent.clear(cgpa)
    await userEvent.type(cgpa, '8.1')
    await userEvent.selectOptions(screen.getByLabelText('Degree'), '1')
    await userEvent.click(screen.getByRole('button', { name: 'Save education' }))
    expect(api.put).toHaveBeenCalledWith('/students/me/profile', expect.objectContaining({ cgpa: 8.1, degree_id: 1, branch_id: null }))
    expect(await screen.findByText('Education saved.')).toBeInTheDocument()
    expect(onSaved).toHaveBeenCalled()
  })
})

describe('Skills (FR-S-04)', () => {
  it('adds a dictionary skill and removes one, saving the whole set each time', async () => {
    const onSaved = vi.fn()
    api.get.mockResolvedValue({ data: page([skill(3, 'React')]) })
    api.put.mockResolvedValue({ data: profile() })
    const current = profile({ skills: [{ skill: skill(1, 'Python'), proficiency: 'advanced', source: 'manual' }] })
    renderPage(<SkillsSection profile={current} onSaved={onSaved} />, { user: users.student })
    await userEvent.type(screen.getByRole('combobox', { name: 'Add a skill' }), 'reactjs')
    await userEvent.click(await screen.findByRole('option', { name: /React/ }))
    expect(api.put).toHaveBeenLastCalledWith('/students/me/skills', {
      skills: [{ skill_id: 1, proficiency: 'advanced' }, { skill_id: 3, proficiency: null }],
    })
    await userEvent.click(screen.getByRole('button', { name: 'Remove Python' }))
    expect(api.put).toHaveBeenLastCalledWith('/students/me/skills', { skills: [] })
  })
})

describe('Resume (FR-S-06, FR-S-07, BR-06)', () => {
  const pdf = () => new File(['%PDF-1.7 …'], 'cv.pdf', { type: 'application/pdf' })

  it('adds nothing until the student confirms, then adds only the chosen skills', async () => {
    const onSaved = vi.fn()
    api.post.mockImplementation((url) => Promise.resolve({ data: url.endsWith('/confirm') ? profile() : {
      resume: { original_filename: 'cv.pdf', size_bytes: 2048, page_count: 1, uploaded_at: '2027-01-10T10:00:00Z' },
      extracted_skills: [skill(1, 'Python'), skill(2, 'SQL'), skill(4, 'Docker')],
    } }))
    const current = profile({ skills: [{ skill: skill(1, 'Python'), proficiency: null, source: 'manual' }] })
    const { container } = renderPage(<ResumeSection profile={current} onSaved={onSaved} onChanged={vi.fn()} />, { user: users.student })
    await userEvent.upload(container.querySelector('#resume-file'), pdf())
    const found = await screen.findByRole('list', { name: 'Skills found in your resume' })
    expect(within(found).getByText('Python (already on profile)')).toBeInTheDocument()
    expect(api.post).toHaveBeenCalledTimes(1) // only the upload so far: nothing confirmed yet
    await userEvent.click(within(found).getByRole('checkbox', { name: 'Docker' })) // untick Docker
    await userEvent.click(screen.getByRole('button', { name: 'Add 1 skill' }))
    expect(api.post).toHaveBeenLastCalledWith('/students/me/resume/confirm', { skill_ids: [2] })
    expect(await screen.findByText('1 skill added to your profile.')).toBeInTheDocument()
    expect(onSaved).toHaveBeenCalled()
  })

  it('refuses a non-PDF or oversized file before uploading (NFR-08 on the client)', async () => {
    const { container } = renderPage(<ResumeSection profile={profile()} onSaved={vi.fn()} onChanged={vi.fn()} />, { user: users.student })
    const input = container.querySelector('#resume-file')
    await userEvent.upload(input, new File(['x'], 'cv.docx', { type: 'application/msword' }), { applyAccept: false })
    expect(await screen.findByText('Please choose a PDF file.')).toBeInTheDocument()
    const big = new File([new Uint8Array(5 * 1024 * 1024 + 1)], 'big.pdf', { type: 'application/pdf' })
    await userEvent.upload(input, big)
    expect(await screen.findByText('The file is larger than 5 MB.')).toBeInTheDocument()
    expect(api.post).not.toHaveBeenCalled()
  })

  it('shows the server reason when the PDF has no text layer', async () => {
    api.post.mockRejectedValue({ status: 422, code: 'RESUME_NO_TEXT', message: 'This PDF has no selectable text.' })
    const { container } = renderPage(<ResumeSection profile={profile()} onSaved={vi.fn()} onChanged={vi.fn()} />, { user: users.student })
    await userEvent.upload(container.querySelector('#resume-file'), pdf())
    expect(await screen.findByText('This PDF has no selectable text.')).toBeInTheDocument()
  })
})

describe('Register (FR-S-01, FR-R-01)', () => {
  it('asks a recruiter for the company and sends it with the account', async () => {
    const register = vi.fn().mockResolvedValue({ ...users.recruiter, approval_status: 'pending' })
    renderPage(<Register />, { route: '/register?role=recruiter', auth: { register } })
    await userEvent.type(screen.getByLabelText('Full name'), 'Rec Ruiter')
    await userEvent.type(screen.getByLabelText('Email'), 'r@demo.example')
    await userEvent.type(screen.getByLabelText('Password'), 'short')
    expect(screen.getByRole('button', { name: 'Create account' })).toBeDisabled() // < 8 characters
    await userEvent.type(screen.getByLabelText('Password'), '-but-long-now')
    expect(screen.getByRole('button', { name: 'Create account' })).toBeDisabled() // company still missing
    await userEvent.type(screen.getByLabelText('Company name'), 'Acme Labs')
    await userEvent.click(screen.getByRole('button', { name: 'Create account' }))
    expect(register).toHaveBeenCalledWith(expect.objectContaining({
      role: 'recruiter', email: 'r@demo.example', company: { name: 'Acme Labs', website: null, description: null },
    }))
    expect(await screen.findByTestId('location')).toHaveTextContent('/recruiter')
  })

  it('offers only the student and recruiter roles (BR-07)', () => {
    renderPage(<Register />, { route: '/register' })
    expect(screen.getAllByRole('radio').map((r) => r.value)).toEqual(['student', 'recruiter'])
    expect(screen.queryByLabelText('Company name')).not.toBeInTheDocument()
  })

  it('tells each role that the site covers India only', async () => {
    renderPage(<Register />, { route: '/register' })
    expect(screen.getByText('For internships in India only.')).toBeInTheDocument()
    expect(screen.getByText('Find internships located in India, or remote within India.')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('radio', { name: 'Recruiter' }))
    expect(screen.getByText('Post internships located in India, or remote within India.')).toBeInTheDocument()
  })
})

describe('Saved (FR-S-12)', () => {
  it('lists saved internships and unsaves one with source=saved', async () => {
    const listing = { ...internshipSummary(), saved: true, applied: false, eligibility: { eligible: true, reasons: [] } }
    routeGets(api, { '/students/me/saved': page([listing]) })
    api.delete.mockResolvedValue({ data: null })
    renderPage(<Saved />, { user: users.student })
    expect(await screen.findByText('Backend Intern')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /saved/i }))
    expect(api.delete).toHaveBeenCalledWith('/internships/7/save')
    await waitFor(() => expect(api.get).toHaveBeenCalledTimes(2)) // reloaded after unsaving
  })

  it('suggests recommendations when nothing is saved', async () => {
    routeGets(api, { '/students/me/saved': page([]) })
    renderPage(<Saved />, { user: users.student })
    expect(await screen.findByText('Nothing saved yet')).toBeInTheDocument()
  })
})

describe('Admin users (FR-A-04)', () => {
  it('deactivates another user but offers no button for the admin themself', async () => {
    const list = [{ ...users.admin, created_at: '2027-01-01T00:00:00Z' }, { ...users.student, created_at: '2027-01-02T00:00:00Z' }]
    routeGets(api, { '/admin/users': page(list) })
    api.patch.mockResolvedValue({ data: { ...users.student, is_active: false } })
    renderPage(<UsersTab />, { user: users.admin })
    const rows = await screen.findAllByRole('row')
    expect(within(rows[1]).queryByRole('button')).not.toBeInTheDocument() // the admin's own row
    await userEvent.click(within(rows[2]).getByRole('button', { name: 'Deactivate' }))
    expect(api.patch).toHaveBeenCalledWith('/admin/users/1', { is_active: false })
    expect(await within(rows[2]).findByText('Deactivated')).toBeInTheDocument()
  })
})

describe('Admin skills (FR-A-05)', () => {
  const row = { id: 9, name: 'Reactjs', skill_type: 'technical', is_active: true, usage: { students: 3, internships: 1 }, aliases: [] }

  it('renames a skill, and sends nothing when the name is unchanged', async () => {
    const onChanged = vi.fn()
    api.patch.mockResolvedValue({ data: { ...row, name: 'React' } })
    renderPage(<SkillAdminRow skill={row} onChanged={onChanged} onError={vi.fn()} />, { user: users.admin })
    await userEvent.click(screen.getByRole('button', { name: 'Rename' }))
    const input = screen.getByLabelText('New name for Reactjs')
    expect(screen.getByRole('button', { name: 'Save name' })).toBeDisabled() // still the old name
    await userEvent.clear(input)
    await userEvent.type(input, 'React')
    await userEvent.click(screen.getByRole('button', { name: 'Save name' }))
    expect(api.patch).toHaveBeenCalledWith('/admin/skills/9', { name: 'React' })
    await waitFor(() => expect(onChanged).toHaveBeenCalled())
    expect(screen.queryByLabelText('New name for Reactjs')).not.toBeInTheDocument()
  })

  it('shows the server error when the new name is taken', async () => {
    const onError = vi.fn()
    const taken = { status: 409, code: 'SKILL_CONFLICT', message: 'A skill or alias already uses this name.' }
    api.patch.mockRejectedValue(taken)
    renderPage(<SkillAdminRow skill={row} onChanged={vi.fn()} onError={onError} />, { user: users.admin })
    await userEvent.click(screen.getByRole('button', { name: 'Rename' }))
    await userEvent.type(screen.getByLabelText('New name for Reactjs'), '2')
    await userEvent.click(screen.getByRole('button', { name: 'Save name' }))
    await waitFor(() => expect(onError).toHaveBeenLastCalledWith(taken))
    expect(screen.getByLabelText('New name for Reactjs')).toBeInTheDocument() // kept open to correct it
  })
})
