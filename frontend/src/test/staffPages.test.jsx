/** Recruiter and admin pages against a mocked API. */
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import api, { downloadFile } from '../api/client.js'
import AdminPanel from '../pages/admin/AdminPanel.jsx'
import Applicants from '../pages/recruiter/Applicants.jsx'
import PostingEditor from '../pages/recruiter/PostingEditor.jsx'
import RecruiterDashboard from '../pages/recruiter/RecruiterDashboard.jsx'
import { applicant, internshipSummary, options, page, users } from './fixtures.js'
import { routeGets } from './mockApi.js'
import { renderPage } from './render.jsx'

// vi.mock is hoisted above the imports, so the factory loads the helper itself.
vi.mock('../api/client.js', async (importOriginal) => (await import('./mockApi.js')).mockClient(importOriginal))

beforeEach(() => vi.clearAllMocks())

const me = (over) => ({
  user: users.recruiter, company: { id: 3, name: 'Acme Labs', website: null, description: null },
  job_title: 'HR', approval_status: 'approved', rejection_reason: null, ...over,
})

describe('RecruiterDashboard (FR-R-02, FR-R-06)', () => {
  it('shows a pending recruiter the approval notice, not the postings', async () => {
    routeGets(api, { '/recruiters/me': me({ approval_status: 'pending' }) })
    renderPage(<RecruiterDashboard />, { user: users.recruiter })
    expect(await screen.findByText('Your account is awaiting admin approval')).toBeInTheDocument()
    expect(api.get).not.toHaveBeenCalledWith('/recruiter/internships', expect.anything())
  })

  it('labels expired postings and offers only the allowed actions', async () => {
    const posting = (over) => ({ ...internshipSummary(), status: 'open', expired: false, rejection_reason: null,
      applicant_counts: { total: 0, by_status: {} }, ...over })
    routeGets(api, { '/recruiters/me': me(), '/recruiter/internships': page([
      posting({ id: 1, title: 'Old role', expired: true, applicant_counts: { total: 3, by_status: { applied: 2, rejected: 1 } } }),
      posting({ id: 2, title: 'Rejected role', status: 'rejected', rejection_reason: 'Stipend missing.' }),
      posting({ id: 3, title: 'Done role', status: 'closed' }),
    ]) })
    renderPage(<RecruiterDashboard />, { user: users.recruiter })
    const old = (await screen.findByText('Old role')).closest('tr')
    expect(within(old).getByText('Expired')).toBeInTheDocument()
    expect(within(old).getByText('(2 new)')).toBeInTheDocument()
    expect(within(old).getByRole('link', { name: 'Applicants' })).toHaveAttribute('href', '/recruiter/internships/1/applicants')
    expect(within(old).getByRole('button', { name: 'Close' })).toBeInTheDocument()
    const rejected = screen.getByText('Rejected role').closest('tr')
    expect(within(rejected).getByText('Reason: Stipend missing.')).toBeInTheDocument()
    expect(within(rejected).queryByRole('button', { name: 'Close' })).not.toBeInTheDocument()
    const closed = screen.getByText('Done role').closest('tr')
    expect(within(closed).queryByRole('link', { name: 'Edit' })).not.toBeInTheDocument()
  })
})

describe('PostingEditor (FR-R-04)', () => {
  it('says the internship must be in India', () => {
    renderPage(<PostingEditor options={options} posting={null} />, { user: users.recruiter })
    expect(screen.getByText('The internship must be in an Indian city, or remote within India.')).toBeInTheDocument()
    expect(screen.getByRole('option', { name: 'Remote (within India)' })).toHaveValue('remote')
  })

  it('lists problems and sends nothing when the form is incomplete', async () => {
    renderPage(<PostingEditor options={options} posting={null} />, { user: users.recruiter })
    await userEvent.type(screen.getByLabelText('Title'), 'ML')
    await userEvent.click(screen.getByRole('button', { name: 'Submit for approval' }))
    const alert = screen.getByRole('alert')
    expect(alert).toHaveTextContent('Title needs at least 3 characters.')
    expect(alert).toHaveTextContent('Add at least one required skill.')
    expect(api.post).not.toHaveBeenCalled()
  })

  it('shows why a rejected posting was rejected and offers to resubmit', () => {
    const posting = { ...internshipSummary(), description: 'x'.repeat(60), preferred_skills: [], openings: 1, start_date: '2027-03-01',
      min_cgpa: null, eligible_degrees: [], eligible_branches: [], eligible_years: [], status: 'rejected', expired: false,
      rejection_reason: 'Stipend missing' }
    renderPage(<PostingEditor options={options} posting={posting} />, { user: users.recruiter })
    expect(screen.getByText(/Rejected: Stipend missing/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Resubmit for approval' })).toBeInTheDocument()
    expect(screen.getByLabelText('Title')).toHaveValue('Backend Intern')
  })
})

describe('Applicants (FR-R-08, FR-R-10)', () => {
  it('ranks by match, states the fairness rule, and offers only valid next statuses', async () => {
    routeGets(api, { '/recruiter/internships/7/applicants': page([applicant()]), '/recruiter/internships/7': { ...internshipSummary(), status: 'open' } })
    api.patch.mockResolvedValue({ data: applicant({ status: 'under_review' }) })
    renderPage(<Applicants />, { user: users.recruiter, route: '/recruiter/internships/7/applicants', path: '/recruiter/internships/:id/applicants' })
    expect(await screen.findByText('60%')).toBeInTheDocument()
    expect(screen.getByText(/Names, browsing activity and other personal details are not used/)).toBeInTheDocument()
    expect(api.get).toHaveBeenCalledWith('/recruiter/internships/7/applicants', expect.objectContaining({ params: { sort: 'match', status: undefined, page: 1, size: 20 } }))

    const menu = screen.getByRole('combobox', { name: 'Change status of Test Student' })
    expect(within(menu).getAllByRole('option').map((o) => o.textContent)).toEqual(['Move to…', 'Under review', 'Rejected'])
    await userEvent.selectOptions(menu, 'under_review')
    expect(api.patch).toHaveBeenCalledWith('/recruiter/applications/21/status', { status: 'under_review' })
    await waitFor(() => expect(within(screen.getByRole('combobox', { name: 'Change status of Test Student' })).getAllByRole('option')
      .map((o) => o.textContent)).toEqual(['Move to…', 'Shortlisted', 'Rejected']))
  })

  it("downloads an applicant's CV, and says so when there is none", async () => {
    routeGets(api, { '/recruiter/internships/7/applicants': page([applicant()]), '/recruiter/internships/7': { ...internshipSummary(), status: 'open' } })
    renderPage(<Applicants />, { user: users.recruiter, route: '/recruiter/internships/7/applicants', path: '/recruiter/internships/:id/applicants' })
    await userEvent.click(await screen.findByRole('button', { name: 'Download CV of Test Student' }))
    expect(downloadFile).toHaveBeenCalledWith('/recruiter/applications/21/resume', 'resume-Test Student.pdf')
    downloadFile.mockRejectedValueOnce({ status: 404, code: 'NOT_FOUND', message: 'Not found.' })
    await userEvent.click(screen.getByRole('button', { name: 'Download CV of Test Student' }))
    expect(await screen.findByText('Test Student has not uploaded a resume.')).toBeInTheDocument()
  })
})

describe('AdminPanel', () => {
  it('switches tabs with the arrow keys', async () => {
    routeGets(api, { '/admin/recruiters': page([]), '/admin/internships': page([]) })
    renderPage(<AdminPanel />, { user: users.admin })
    const first = screen.getByRole('tab', { name: 'Recruiters' })
    expect(first).toHaveAttribute('aria-selected', 'true')
    first.focus()
    await userEvent.keyboard('{ArrowRight}')
    expect(screen.getByRole('tab', { name: 'Postings' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByRole('tab', { name: 'Postings' })).toHaveFocus()
    expect(screen.getByRole('tabpanel', { name: 'Postings' })).toBeInTheDocument()
    await userEvent.keyboard('{ArrowLeft}{ArrowLeft}')
    expect(screen.getByRole('tab', { name: 'Analytics' })).toHaveAttribute('aria-selected', 'true')
  })

  it('requires a reason before rejecting a posting', async () => {
    const posting = { ...internshipSummary(), description: 'd', preferred_skills: [], openings: 1, start_date: '2027-03-01', min_cgpa: null,
      eligible_degrees: [], eligible_branches: [], eligible_years: [], status: 'pending_approval', posted_by: { id: 2, full_name: 'Rec', email: 'r@demo.example' } }
    routeGets(api, { '/admin/recruiters': page([]), '/admin/internships': page([posting]) })
    api.post.mockResolvedValue({ data: {} })
    renderPage(<AdminPanel />, { user: users.admin })
    expect(await screen.findByRole('tab', { name: 'Postings, 1 pending' })).toBeInTheDocument() // work waiting (wireframe §8.12)
    await userEvent.click(screen.getByRole('tab', { name: /^Postings/ }))
    await userEvent.click(await screen.findByRole('button', { name: 'Reject' }))
    const dialog = screen.getByRole('dialog')
    expect(within(dialog).getByRole('button', { name: 'Reject posting' })).toBeDisabled()
    await userEvent.type(within(dialog).getByLabelText('Reason'), 'No stipend given')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Reject posting' }))
    expect(api.post).toHaveBeenCalledWith('/admin/internships/7/reject', { reason: 'No stipend given' })
  })
})
