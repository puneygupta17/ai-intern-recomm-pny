/** Student pages against a mocked API: empty states, actions and the source parameter (FR-E-08). */
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import api from '../api/client.js'
import Applications from '../pages/student/Applications.jsx'
import InternshipDetail from '../pages/student/InternshipDetail.jsx'
import DeleteAccountSection from '../pages/student/profile/DeleteAccountSection.jsx'
import Recommendations from '../pages/student/Recommendations.jsx'
import ResumeSection from '../pages/student/profile/ResumeSection.jsx'
import SkillsSection from '../pages/student/profile/SkillsSection.jsx'
import Search from '../pages/student/Search.jsx'
import { application, internshipSummary, page, recommendation, skill, users } from './fixtures.js'
import { fails, routeGets } from './mockApi.js'
import { renderPage } from './render.jsx'

// vi.mock is hoisted above the imports, so the factory loads the helper itself.
vi.mock('../api/client.js', async (importOriginal) => (await import('./mockApi.js')).mockClient(importOriginal))

beforeEach(() => vi.clearAllMocks())

const recs = (over) => ({ items: [], reason: null, cold_start: false, model_version: 'hybrid-1.0', generated_at: '2027-01-10T00:00:00Z', ...over })

describe('Recommendations (FR-S-08)', () => {
  it('asks for a profile when it is incomplete', async () => {
    routeGets(api, { '/students/me/recommendations': recs({ reason: 'PROFILE_INCOMPLETE', cold_start: true }) })
    renderPage(<Recommendations />, { user: users.student })
    expect(await screen.findByText('Complete your profile to get recommendations')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Go to profile' })).toHaveAttribute('href', '/student/profile')
  })

  it('points to search when nothing is eligible', async () => {
    routeGets(api, { '/students/me/recommendations': recs({ reason: 'NO_ELIGIBLE_INTERNSHIPS' }) })
    renderPage(<Recommendations />, { user: users.student })
    expect(await screen.findByText(/No open internships match your eligibility/)).toBeInTheDocument()
  })

  it('explains cold start and dismisses a card with source=recommendation', async () => {
    const second = recommendation({ rank: 2, internship: internshipSummary({ id: 8, title: 'Data Intern' }) })
    routeGets(api, { '/students/me/recommendations': recs({ items: [recommendation(), second], cold_start: true }) })
    api.post.mockResolvedValue({ data: null })
    renderPage(<Recommendations />, { user: users.student })
    expect(await screen.findByText(/New here\?/)).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Recommended for you (2)' })).toBeInTheDocument()
    const card = screen.getByRole('article', { name: 'Backend Intern' })
    await userEvent.click(within(card).getByRole('button', { name: 'Not interested' }))
    await waitFor(() => expect(screen.queryByRole('article', { name: 'Backend Intern' })).not.toBeInTheDocument())
    expect(api.post).toHaveBeenCalledWith('/internships/7/dismiss', {}, { params: { source: 'recommendation' } })
    expect(screen.getByRole('article', { name: 'Data Intern' })).toBeInTheDocument()
  })

  it('saves a card', async () => {
    routeGets(api, { '/students/me/recommendations': recs({ items: [recommendation()] }) })
    api.put.mockResolvedValue({ data: null })
    renderPage(<Recommendations />, { user: users.student })
    await userEvent.click(await screen.findByRole('button', { name: 'Save' }))
    expect(await screen.findByRole('button', { name: 'Saved' })).toHaveAttribute('aria-pressed', 'true')
    expect(api.put).toHaveBeenCalledWith('/internships/7/save', null, { params: { source: 'recommendation' } })
  })

  it('offers a retry when loading fails', async () => {
    routeGets(api, { '/students/me/recommendations': fails(500, 'INTERNAL_ERROR', 'Something went wrong.') })
    renderPage(<Recommendations />, { user: users.student })
    expect(await screen.findByText("Couldn't load recommendations.")).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument()
  })
})

describe('Matching fixes', () => {
  it('shows matched preferences, and undoes "Not interested"', async () => {
    const item = recommendation()
    item.explanation.matched_preferences = [{ type: 'WORK_MODE', text: 'Remote, as you prefer' }]
    routeGets(api, { '/students/me/recommendations': recs({ items: [item] }) })
    api.post.mockResolvedValue({ data: null })
    api.delete.mockResolvedValue({ data: null })
    renderPage(<Recommendations />, { user: users.student })
    expect(await screen.findByRole('list', { name: 'Matches your preferences' })).toHaveTextContent('Remote, as you prefer')
    await userEvent.click(screen.getByRole('button', { name: 'Not interested' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Undo' }))
    expect(api.delete).toHaveBeenCalledWith('/internships/7/dismiss')
    expect(await screen.findByRole('article', { name: 'Backend Intern' })).toBeInTheDocument()
  })

  const showImported = async (over) => {
    const imported = { ...internshipSummary(), source: 'greenhouse', location_text: 'Pune; Mumbai', external_url: 'https://example.com/job?ref=a&x=1',
      description: 'Build APIs.', preferred_skills: [], openings: 1, start_date: '2027-02-01', min_cgpa: null, eligible_degrees: [],
      eligible_branches: [], eligible_years: [], saved: false, applied: false, application_id: null,
      eligibility: { eligible: true, reasons: [] }, explanation: null, ...over }
    routeGets(api, { '/internships/7/skill-gap': { matched_required: [], missing_required: [], matched_preferred: [], missing_preferred: [] },
      '/internships/7': imported })
    renderPage(<InternshipDetail />, { user: users.student, route: '/student/internships/7', path: '/student/internships/:id' })
    await screen.findByRole('heading', { level: 1, name: 'Backend Intern' })
  }

  it('does not claim eligibility for an imported posting without rules, and asks for a profile without a score', async () => {
    await showImported()
    expect(screen.getByText(/Eligibility not listed, check the company’s page/)).toBeInTheDocument()
    expect(screen.getByText('Location as listed: Pune; Mumbai')).toBeInTheDocument()
    expect(screen.queryByText(/You meet the eligibility/)).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Complete your profile' })).toBeInTheDocument()
  })

  it.each([
    ['greenhouse', 'Apply on Acme Labs’s site ↗'],
    ['lever', 'Apply on Acme Labs’s site ↗'],
    ['himalayas', 'Apply on Himalayas ↗'],
  ])('sends %s applicants to the unchanged link and hides placeholders', async (source, name) => {
    await showImported({ source })
    const link = screen.getByRole('link', { name })
    expect(link).toHaveAttribute('href', 'https://example.com/job?ref=a&x=1')
    expect(link).toHaveAttribute('rel', 'noopener noreferrer')
    expect(screen.queryByLabelText(/Cover note/)).toBeNull()
    expect(screen.queryByText(/₹|3 months|Apply by|Starts/)).toBeNull()
  })

  it('credits Himalayas with a visible link and does not call it the company’s site', async () => {
    await showImported({ source: 'himalayas' })
    for (const link of screen.getAllByRole('link', { name: 'Himalayas' })) expect(link).toHaveAttribute('href', 'https://himalayas.app')
    expect(screen.getByText(/check the listing on Himalayas/)).toBeInTheDocument()
    expect(screen.queryByText(/company’s (site|page)|own careers site/)).toBeNull()
  })

  it('cannot lose a skill to a second add while the first is saving', async () => {
    routeGets(api, { '/skills': page([skill(1, 'Python'), skill(2, 'SQL')]) })
    api.put.mockReturnValue(new Promise(() => {}))
    renderPage(<SkillsSection profile={{ skills: [] }} onSaved={vi.fn()} />, { user: users.student })
    const box = screen.getByRole('combobox', { name: 'Add a skill' })
    await userEvent.type(box, 'p')
    await userEvent.click(await screen.findByRole('option', { name: /Python/ }))
    await userEvent.type(box, 's')
    expect(box).toHaveAttribute('readonly')
    expect(api.put).toHaveBeenCalledTimes(1)
  })

  it('says when no skill matches', async () => {
    routeGets(api, { '/skills': page([]) })
    renderPage(<SkillsSection profile={{ skills: [] }} onSaved={vi.fn()} />, { user: users.student })
    await userEvent.type(screen.getByRole('combobox', { name: 'Add a skill' }), 'zzz')
    expect(await screen.findByText('No match')).toBeInTheDocument()
  })

  it('keeps the skills found in a resume after Cancel', async () => {
    api.post.mockResolvedValue({ data: { extracted_skills: [skill(1, 'Python')] } })
    renderPage(<ResumeSection profile={{ skills: [], resume: null }} onSaved={vi.fn()} onChanged={vi.fn()} />, { user: users.student })
    await userEvent.upload(document.getElementById('resume-file'), new File(['%PDF-'], 'cv.pdf', { type: 'application/pdf' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Cancel' }))
    await userEvent.click(screen.getByRole('button', { name: 'Review skills found in your resume' }))
    expect(screen.getByRole('checkbox', { name: 'Python' })).toBeChecked()
  })
})

describe('Search (FR-S-11)', () => {
  it('keeps filters in the URL and sends them to the API', async () => {
    routeGets(api, { '/internships': page([]), '/meta/options': { degrees: [], branches: [], categories: [], cities: [], work_modes: ['remote'] } })
    renderPage(<Search />, { user: users.student, route: '/student/internships?q=data&eligible_only=true' })
    expect(await screen.findByText('No internships match these filters')).toBeInTheDocument()
    expect(api.get).toHaveBeenCalledWith('/internships', expect.objectContaining({ params: { q: 'data', eligible_only: 'true', page: 1, size: 10 } }))
    await userEvent.selectOptions(screen.getByLabelText('Sort'), 'stipend')
    expect(screen.getByTestId('location')).toHaveTextContent('sort=stipend')
  })

  it('collapses the filters behind a button that counts the active ones, for small screens', async () => {
    routeGets(api, { '/internships': page([]), '/meta/options': { degrees: [], branches: [], categories: [], cities: [], work_modes: ['remote'] } })
    renderPage(<Search />, { user: users.student, route: '/student/internships?q=data&sort=stipend&eligible_only=true' })
    const button = screen.getByRole('button', { name: 'Filters (1 active)' }) // the search text and the sort order are not counted
    const panel = document.getElementById(button.getAttribute('aria-controls'))
    expect(button).toHaveAttribute('aria-expanded', 'false')
    expect(panel).toHaveClass('max-lg:hidden') // jsdom has no media queries, so check the class

    button.focus()
    await userEvent.keyboard('{Enter}')
    expect(button).toHaveAttribute('aria-expanded', 'true')
    expect(panel).not.toHaveClass('max-lg:hidden')

    await userEvent.selectOptions(await screen.findByLabelText('Work mode'), 'remote')
    expect(button).toHaveAccessibleName('Filters (2 active)')
    expect(button).toHaveAttribute('aria-expanded', 'true') // applying a filter keeps the panel open
  })

  it('says it covers India only, and what a chosen city leaves out', async () => {
    const cities = [{ id: 2, name: 'Pune', state: 'Maharashtra' }]
    routeGets(api, { '/internships': page([]), '/meta/options': { degrees: [], branches: [], categories: [], cities, work_modes: [] } })
    renderPage(<Search />, { user: users.student, route: '/student/internships?city_id=2' })
    expect(screen.getByText('Internships in India only.')).toBeInTheDocument()
    expect(await screen.findByText('No internships match these filters')).toBeInTheDocument()
    expect(screen.getByLabelText('City')).toHaveAccessibleDescription(/Leaves out internships with no city listed/)
  })

  it('labels ineligible results instead of hiding them (OI-1)', async () => {
    const listing = { ...internshipSummary(), saved: false, applied: false,
      eligibility: { eligible: false, reasons: [{ rule: 'MIN_CGPA', message: 'Needs CGPA 8.0 or above.' }] } }
    routeGets(api, { '/internships': page([listing]), '/meta/options': { degrees: [], branches: [], categories: [], cities: [], work_modes: [] } })
    renderPage(<Search />, { user: users.student })
    expect(await screen.findByText(/Needs CGPA 8.0 or above/)).toBeInTheDocument()
  })
})

describe('InternshipDetail (FR-S-09, FR-S-14)', () => {
  const detail = (over) => ({
    ...internshipSummary(), description: 'Build APIs.', preferred_skills: [], openings: 1, start_date: '2027-03-01', min_cgpa: 8,
    eligible_degrees: [], eligible_branches: [], eligible_years: [], saved: false, applied: false, application_id: null,
    eligibility: { eligible: true, reasons: [] }, explanation: recommendation().explanation, ...over,
  })
  const gap = { matched_required: [skill(1, 'Python')], missing_required: [skill(2, 'SQL')], matched_preferred: [], missing_preferred: [] }

  it('disables Apply and says why when the student is not eligible', async () => {
    routeGets(api, { '/internships/7/skill-gap': gap,
      '/internships/7': detail({ eligibility: { eligible: false, reasons: [{ rule: 'MIN_CGPA', message: 'Needs CGPA 8.0 or above.' }] } }) })
    renderPage(<InternshipDetail />, { user: users.student, route: '/student/internships/7?source=search', path: '/student/internships/:id' })
    expect(await screen.findByText(/Not eligible: Needs CGPA 8.0 or above/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Apply' })).toBeDisabled()
    expect(api.get).toHaveBeenCalledWith('/internships/7', expect.objectContaining({ params: { source: 'search' } }))
  })

  it('shows the skill gap and the score table, and applies with the cover note', async () => {
    routeGets(api, { '/internships/7/skill-gap': gap, '/internships/7': detail() })
    api.post.mockResolvedValue({ data: application() })
    renderPage(<InternshipDetail />, { user: users.student, route: '/student/internships/7?source=recommendation', path: '/student/internships/:id' })
    expect(await screen.findByRole('list', { name: 'Required skills you are missing' })).toHaveTextContent('SQL')
    expect(screen.getByRole('table', { name: 'Score breakdown' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Apply' }))
    expect(api.post).not.toHaveBeenCalled() // the first click only opens the dialog
    await userEvent.type(screen.getByLabelText('Cover note (optional)'), 'I like APIs.')
    expect(screen.getByText('12/1000')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Send application' }))
    expect(await screen.findByText(/Application sent/)).toBeInTheDocument()
    expect(api.post).toHaveBeenCalledWith('/internships/7/applications', { cover_note: 'I like APIs.' }, { params: { source: 'recommendation' } })
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(screen.queryByRole('button', { name: 'Apply' })).toBeNull()
    expect(screen.getByRole('link', { name: 'Track your application' })).toHaveFocus()
  })

  it('keeps the dialog and the note when sending fails', async () => {
    routeGets(api, { '/internships/7/skill-gap': gap, '/internships/7': detail() })
    api.post.mockRejectedValue({ status: 500, code: 'X', message: 'Could not send.' })
    renderPage(<InternshipDetail />, { user: users.student, route: '/student/internships/7', path: '/student/internships/:id' })
    await userEvent.click(await screen.findByRole('button', { name: 'Apply' }))
    await userEvent.type(screen.getByLabelText('Cover note (optional)'), 'Hi')
    await userEvent.click(screen.getByRole('button', { name: 'Send application' }))
    expect(within(screen.getByRole('dialog')).getByRole('alert')).toHaveTextContent('Could not send.')
    expect(screen.getByLabelText('Cover note (optional)')).toHaveValue('Hi')
  })

  it('shows a not-found page for an unknown or unpublished internship', async () => {
    routeGets(api, { '/internships/7': fails(404, 'NOT_FOUND') })
    renderPage(<InternshipDetail />, { user: users.student, route: '/student/internships/7', path: '/student/internships/:id' })
    expect(await screen.findByText('Internship not found')).toBeInTheDocument()
  })
})

describe('Applications (FR-S-15, OI-4)', () => {
  it('offers withdraw only before shortlisting, and asks first', async () => {
    const items = [application(), application({ id: 12, status: 'shortlisted', internship: internshipSummary({ id: 9, title: 'ML Intern' }) })]
    routeGets(api, { '/students/me/applications': page(items) })
    api.post.mockResolvedValue({ data: application({ status: 'withdrawn' }) })
    renderPage(<Applications />, { user: users.student })
    const rows = await screen.findAllByRole('row')
    expect(within(rows[1]).getByRole('button', { name: 'Withdraw' })).toBeInTheDocument()
    expect(within(rows[2]).queryByRole('button', { name: 'Withdraw' })).not.toBeInTheDocument()

    await userEvent.click(within(rows[1]).getByRole('button', { name: 'Withdraw' }))
    const dialog = screen.getByRole('dialog', { name: 'Withdraw this application?' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Withdraw' }))
    expect(api.post).toHaveBeenCalledWith('/applications/11/withdraw')
    await waitFor(() => expect(within(screen.getAllByRole('row')[1]).getByText('Withdrawn')).toBeInTheDocument())
    expect(within(screen.getAllByRole('row')[1]).queryByRole('button', { name: 'Withdraw' })).not.toBeInTheDocument()
  })

  it('shows the status history on request', async () => {
    routeGets(api, { '/students/me/applications': page([application()]) })
    renderPage(<Applications />, { user: users.student })
    await userEvent.click(await screen.findByRole('button', { name: 'History' }))
    expect(screen.getByRole('list', { name: 'Status history for Backend Intern' })).toHaveTextContent('Applied')
  })
})

describe('Delete account (FR-S-17)', () => {
  it('keeps focus in the password field while typing, then deletes and logs out', async () => {
    api.post.mockResolvedValue({ data: null })
    const { auth } = renderPage(<DeleteAccountSection />, { user: users.student })
    await userEvent.click(screen.getByRole('button', { name: 'Delete my account' }))
    const field = screen.getByLabelText('Password')
    await userEvent.type(field, 'secret-pass')
    expect(field).toHaveFocus()
    expect(field).toHaveValue('secret-pass')
    await userEvent.click(screen.getByRole('button', { name: 'Delete account' }))
    expect(api.post).toHaveBeenCalledWith('/students/me/delete-account', { password: 'secret-pass' })
    await waitFor(() => expect(auth.logout).toHaveBeenCalled())
  })
})
