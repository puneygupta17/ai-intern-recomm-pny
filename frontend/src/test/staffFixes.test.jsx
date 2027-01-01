/** Break test of 1 Jan 2027: M20-M25, L8, L45, L46, L49, L50 in the shared components and staff pages. */
import { readFileSync } from 'node:fs'
import { join } from 'node:path'

import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import api from '../api/client.js'
import ApplicantDetailModal from '../components/ApplicantDetailModal.jsx'
import ListingCard from '../components/ListingCard.jsx'
import Pagination from '../components/Pagination.jsx'
import SkillAdminRow from '../components/SkillAdminRow.jsx'
import SkillPicker from '../components/SkillPicker.jsx'
import PostingsTab from '../pages/admin/PostingsTab.jsx'
import RecruitersTab from '../pages/admin/RecruitersTab.jsx'
import SkillsTab from '../pages/admin/SkillsTab.jsx'
import UsersTab from '../pages/admin/UsersTab.jsx'
import Applicants from '../pages/recruiter/Applicants.jsx'
import { applicant, internshipSummary, page, skill, users } from './fixtures.js'
import { routeGets } from './mockApi.js'
import { renderPage } from './render.jsx'

// vi.mock is hoisted above the imports, so the factory loads the helper itself.
vi.mock('../api/client.js', async (importOriginal) => (await import('./mockApi.js')).mockClient(importOriginal))

beforeEach(() => vi.resetAllMocks())

const never = () => new Promise(() => {}) // a request that is still running

describe('SkillPicker (M21, M22)', () => {
  const picker = (onAdd, onSubmit) => (
    <form onSubmit={(e) => { e.preventDefault(); onSubmit() }}>
      <SkillPicker label="Skills" selected={[]} onAdd={onAdd} onRemove={() => {}} />
      <button type="submit">Save</button>
    </form>
  )

  it('does not submit the form around it on Enter', async () => {
    routeGets(api, { '/skills': page([]) })
    const onSubmit = vi.fn()
    renderPage(picker(vi.fn(), onSubmit))
    await userEvent.type(screen.getByRole('combobox', { name: 'Skills' }), 'zzz{Enter}')
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('does not add a suggestion that answers older text', async () => {
    api.get.mockImplementation((url, { params }) => (params.q === 'Ja' ? Promise.resolve({ data: page([skill(1, 'Java')]) }) : never()))
    const onAdd = vi.fn()
    renderPage(picker(onAdd, vi.fn()))
    const box = screen.getByRole('combobox', { name: 'Skills' })
    await userEvent.type(box, 'Ja')
    await screen.findByRole('option', { name: /Java/ })
    await userEvent.type(box, 'ngo{Enter}')
    expect(onAdd).not.toHaveBeenCalled()
  })
})

describe('Merge dialog (L46)', () => {
  const row = { ...skill(1, 'JS'), aliases: [], is_active: true, usage: { students: 0, internships: 0 } }

  it('closes the suggestions on the first Escape and the dialog on the second', async () => {
    routeGets(api, { '/skills': page([skill(2, 'JavaScript')]) })
    renderPage(<ul><SkillAdminRow skill={row} onChanged={() => {}} onError={() => {}} /></ul>)
    await userEvent.click(screen.getByRole('button', { name: 'Merge into…' }))
    await userEvent.type(screen.getByRole('combobox', { name: 'Merge into' }), 'Java')
    await screen.findByRole('option', { name: /JavaScript/ })
    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('option', { name: /JavaScript/ })).not.toBeInTheDocument()
    expect(screen.getByRole('dialog')).toBeInTheDocument()
    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })
})

describe('Double clicks (M23, M25)', () => {
  it('sends one request when Save is double-clicked', async () => {
    const onToggleSave = vi.fn(never)
    const listing = { ...internshipSummary(), saved: false, applied: false, eligibility: { eligible: true, reasons: [] } }
    renderPage(<ListingCard listing={listing} source="search" onToggleSave={onToggleSave} />)
    await userEvent.dblClick(screen.getByRole('button', { name: '☆ Save' }))
    expect(onToggleSave).toHaveBeenCalledTimes(1)
  })

  it('creates one skill, with the case-sensitive choice (M20)', async () => {
    routeGets(api, { '/admin/skills': page([]) })
    api.post.mockImplementation(never)
    renderPage(<SkillsTab />, { user: users.admin })
    await userEvent.type(screen.getByLabelText('New skill'), 'Go')
    await userEvent.click(screen.getByLabelText(/^Case-sensitive/))
    await userEvent.dblClick(screen.getByRole('button', { name: 'Add skill' }))
    fireEvent.submit(screen.getByLabelText('New skill').closest('form')) // Enter again while it is saving
    expect(api.post).toHaveBeenCalledTimes(1)
    expect(api.post).toHaveBeenCalledWith('/admin/skills', { name: 'Go', skill_type: 'tool', aliases: [], case_sensitive: true })
  })

  it('approves a recruiter once', async () => {
    const recruiter = { user: users.recruiter, company: { name: 'Acme', website: null }, approval_status: 'pending', created_at: '2027-01-01T00:00:00Z' }
    routeGets(api, { '/admin/recruiters': page([recruiter]) })
    api.post.mockImplementation(never)
    renderPage(<RecruitersTab />, { user: users.admin })
    await userEvent.dblClick(await screen.findByRole('button', { name: 'Approve' }))
    expect(api.post).toHaveBeenCalledTimes(1)
    expect(screen.getByRole('button', { name: 'Reject' })).toBeDisabled()
  })

  it('approves a posting once', async () => {
    const posting = { ...internshipSummary(), description: 'd', preferred_skills: [], status: 'pending_approval',
      posted_by: { id: 2, full_name: 'Rec', email: 'r@demo.example' } }
    routeGets(api, { '/admin/internships': page([posting]) })
    api.post.mockImplementation(never)
    renderPage(<PostingsTab />, { user: users.admin })
    await userEvent.dblClick(await screen.findByRole('button', { name: 'Approve' }))
    expect(api.post).toHaveBeenCalledTimes(1)
  })
})

describe('Long words (M24)', () => {
  it('lets headings and text break inside a word with no spaces', () => {
    const css = readFileSync(join(process.cwd(), 'src/index.css'), 'utf8')
    expect(css).toMatch(/h1, h2, h3, p, li, dt, dd, strong \{ overflow-wrap: anywhere; \}/)
  })
})

describe('Applicant e-mail link (L8)', () => {
  it('cannot add a bcc to the mailto link', async () => {
    const a = applicant()
    const email = 'me?bcc=other@evil.example'
    routeGets(api, { '/recruiter/applications/21': { ...a, student: { ...a.student, email }, skills: [], history: [], cover_note: null } })
    renderPage(<ApplicantDetailModal applicationId={21} onClose={() => {}} />, { user: users.recruiter })
    expect(await screen.findByRole('link', { name: email })).toHaveAttribute('href', 'mailto:me%3Fbcc%3Dother@evil.example')
  })
})

describe('Pagination (L45)', () => {
  it('goes back when the page shown no longer exists', () => {
    const onChange = vi.fn()
    renderPage(<Pagination page={2} size={20} total={20} onChange={onChange} />)
    expect(onChange).toHaveBeenCalledWith(1)
  })
})

describe('Status changes (L49, L50)', () => {
  const show = () => {
    routeGets(api, { '/recruiter/internships/7/applicants': page([applicant({ status: 'under_review' })]),
      '/recruiter/internships/7': { ...internshipSummary(), status: 'open' } })
    renderPage(<Applicants />, { user: users.recruiter, route: '/recruiter/internships/7/applicants', path: '/recruiter/internships/:id/applicants' })
  }
  const menu = () => screen.findByRole('combobox', { name: 'Change status of Test Student' })

  it('asks before rejecting, and Cancel sends nothing', async () => {
    api.patch.mockResolvedValue({ data: applicant({ status: 'rejected' }) })
    show()
    await userEvent.selectOptions(await menu(), 'rejected')
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Cancel' }))
    expect(api.patch).not.toHaveBeenCalled()
    await userEvent.selectOptions(await menu(), 'rejected')
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Move to Rejected' }))
    expect(api.patch).toHaveBeenCalledWith('/recruiter/applications/21/status', { status: 'rejected' })
  })

  it('reloads a filtered applicant list after a change', async () => {
    api.patch.mockResolvedValue({ data: applicant({ status: 'shortlisted' }) })
    show()
    await menu()
    await userEvent.selectOptions(screen.getByLabelText('Status'), 'under_review')
    await waitFor(() => expect(api.get).toHaveBeenCalledWith('/recruiter/internships/7/applicants',
      expect.objectContaining({ params: expect.objectContaining({ status: 'under_review' }) })))
    const before = api.get.mock.calls.length
    await userEvent.selectOptions(await menu(), 'shortlisted')
    await userEvent.click(screen.getByRole('button', { name: 'Move to Shortlisted' }))
    await waitFor(() => expect(api.get.mock.calls.length).toBeGreaterThan(before))
  })

  it('reloads a user list filtered by status after a deactivation', async () => {
    routeGets(api, { '/admin/users': page([{ ...users.student, created_at: '2027-01-01T00:00:00Z' }]) })
    api.patch.mockResolvedValue({ data: { ...users.student, is_active: false } })
    renderPage(<UsersTab />, { user: users.admin })
    await screen.findByRole('button', { name: 'Deactivate' })
    await userEvent.selectOptions(screen.getByLabelText('Status'), 'true')
    await waitFor(() => expect(screen.getByRole('button', { name: 'Deactivate' })).toBeEnabled())
    const before = api.get.mock.calls.length
    await userEvent.click(screen.getByRole('button', { name: 'Deactivate' }))
    await waitFor(() => expect(api.get.mock.calls.length).toBeGreaterThan(before))
  })
})
