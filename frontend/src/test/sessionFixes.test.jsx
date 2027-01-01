/** Fixes from the break test of 1 Jan 2027: sessions across tabs and failures, saving, search links, long lists. */
import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useEffect } from 'react'
import { MemoryRouter, useLocation, useNavigate } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import App from '../App.jsx'
import api, { SESSION_KEY } from '../api/client.js'
import { AuthProvider } from '../context/AuthContext.jsx'
import Register from '../pages/Register.jsx'
import InternshipDetail from '../pages/student/InternshipDetail.jsx'
import Recommendations from '../pages/student/Recommendations.jsx'
import Search from '../pages/student/Search.jsx'
import StudentDashboard from '../pages/student/StudentDashboard.jsx'
import { users } from './fixtures.js'
import { fails, routeGets } from './mockApi.js'
import { renderPage } from './render.jsx'

vi.mock('../api/client.js', async (importOriginal) => (await import('./mockApi.js')).mockClient(importOriginal))

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  window.scrollTo = vi.fn()
})

const other = { ...users.student, id: users.student.id + 100, email: 'other@demo.example', full_name: 'Other Student' }

const listing = (id) => ({
  id, title: `Posting ${id}`, company: { name: 'Acme' }, category: { name: 'Software' }, city: null, location_text: null,
  work_mode: 'remote', stipend_monthly: 1000, duration_months: 3, deadline: '2027-03-01', source: 'recruiter',
  required_skills: [], eligibility: { eligible: true, reasons: [] }, saved: false, applied: false,
})
const page = (items, extra = {}) => ({ items, page: 1, size: 10, total: items.length, ...extra })
const options = { categories: [], cities: [], work_modes: ['onsite', 'remote', 'hybrid'], degrees: [], branches: [] }

const router = {} // the location and navigate() of the app under test
function Spy() {
  const location = useLocation()
  const navigate = useNavigate()
  useEffect(() => {
    Object.assign(router, { location, navigate })
  })
  return null
}

const renderWholeApp = (route) => render(
  <AuthProvider>
    <MemoryRouter initialEntries={[route]}>
      <App />
      <Spy />
    </MemoryRouter>
  </AuthProvider>,
)

/** What the browser does in this tab when another tab changes the token. */
function otherTabSets(token) {
  if (token) localStorage.setItem(SESSION_KEY, token)
  else localStorage.removeItem(SESSION_KEY)
  act(() => {
    window.dispatchEvent(new StorageEvent('storage', { key: SESSION_KEY, newValue: token }))
  })
}

const signedInAs = (user) => routeGets(api, { '/auth/me': user, '/students/me/applications': page([]) })

async function logIn(user, token) {
  api.post.mockResolvedValueOnce({ data: { access_token: token, user } })
  await userEvent.type(await screen.findByLabelText('Email'), user.email)
  await userEvent.type(screen.getByLabelText('Password'), 'secret-pass')
  await userEvent.click(screen.getByRole('button', { name: 'Log in' }))
}

async function openApplicationsSignedIn(route = '/student/applications') {
  localStorage.setItem(SESSION_KEY, 'first')
  signedInAs(users.student)
  const view = renderWholeApp(route)
  await screen.findByRole('heading', { name: 'My applications' })
  return view
}

describe('sessions', () => {
  it('follows an account switch made in another tab (H16)', async () => {
    await openApplicationsSignedIn()
    signedInAs(other)
    otherTabSets('second')
    expect((await screen.findAllByText('Other Student')).length).toBeGreaterThan(0)
    expect(screen.queryByText(users.student.full_name)).not.toBeInTheDocument()
  })

  it('logs out when another tab logs out (H16)', async () => {
    await openApplicationsSignedIn()
    otherTabSets(null)
    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
  })

  it('does not send the next user to the page of the one who logged out (M26)', async () => {
    await openApplicationsSignedIn('/student/applications?q=private')
    await userEvent.click(screen.getByRole('button', { name: 'Log out' }))
    await userEvent.click(screen.getAllByRole('button', { name: 'Log out' }).at(-1))
    signedInAs(other)
    await logIn(other, 'second')
    await waitFor(() => expect(router.location.pathname).toBe('/student'))
    expect(router.location.search).toBe('')
  })

  it.each([
    ['the same user goes back to the page', users.student, '/student/applications'],
    ['another user goes to their own home', other, '/student'],
  ])('after a session ends, %s (M26)', async (_, next, expected) => {
    await openApplicationsSignedIn()
    otherTabSets(null)
    signedInAs(next)
    await logIn(next, 'second')
    await waitFor(() => expect(router.location.pathname).toBe(expected))
  })

  it('keeps the session when /auth/me fails for another reason, and can retry (M27)', async () => {
    localStorage.setItem(SESSION_KEY, 'first')
    routeGets(api, { '/auth/me': fails(500, 'INTERNAL_ERROR', 'Server trouble.') })
    renderWholeApp('/student/applications')
    expect(await screen.findByText('Server trouble.')).toBeInTheDocument()
    expect(localStorage.getItem(SESSION_KEY)).toBe('first')
    signedInAs(users.student)
    await userEvent.click(screen.getByRole('button', { name: 'Retry' }))
    expect(await screen.findByRole('heading', { name: 'My applications' })).toBeInTheDocument()
  })

  it('signs out a deactivated account and says why (M28)', async () => {
    localStorage.setItem(SESSION_KEY, 'first')
    routeGets(api, { '/auth/me': fails(403, 'ACCOUNT_DEACTIVATED', 'This account has been deactivated.') })
    renderWholeApp('/student')
    expect(await screen.findByText('This account has been deactivated.')).toBeInTheDocument()
    expect(localStorage.getItem(SESSION_KEY)).toBeNull()
  })

  async function fillRegistration() {
    await userEvent.type(await screen.findByLabelText('Full name'), 'New Student')
    await userEvent.type(screen.getByLabelText('Email'), 'new@demo.example')
    await userEvent.type(screen.getByLabelText('Password'), 'secret-pass')
    await userEvent.click(screen.getByRole('button', { name: 'Create account' }))
  }

  it('sends a new account to the login page when the login after registering fails (L52)', async () => {
    api.post.mockResolvedValueOnce({ data: {} })
      .mockRejectedValueOnce({ status: 0, code: 'NETWORK_ERROR', message: 'Cannot reach the server.' })
    renderWholeApp('/register')
    await fillRegistration()
    expect(await screen.findByText(/Your account was created/)).toBeInTheDocument()
    expect(screen.getByLabelText('Email')).toHaveValue('new@demo.example')
  })

  it('still shows a refused registration on the form', async () => {
    const register = vi.fn().mockRejectedValue({ status: 409, code: 'EMAIL_EXISTS', message: 'Email taken.', details: null })
    renderPage(<Register />, { auth: { register } })
    await fillRegistration()
    expect(await screen.findByText('Email taken.')).toBeInTheDocument()
  })
})

const student = { user: users.student }

describe('saving', () => {
  it('ignores a second click while the first save is on its way (M23)', async () => {
    routeGets(api, { '/meta/options': options, '/internships': page([listing(1)]) })
    let finish
    api.put.mockReturnValue(new Promise((resolve) => { finish = resolve }))
    renderPage(<Search />, student)
    await userEvent.dblClick(await screen.findByRole('button', { name: 'Save' }))
    expect(api.put).toHaveBeenCalledOnce()
    await act(async () => finish({}))
    expect(screen.getByRole('button', { name: 'Saved' })).toBeEnabled()
  })

  it('keeps one card busy when another card finishes (L48)', async () => {
    const item = (id) => ({
      internship: listing(id), saved: false, score: 0.5, score_percent: 50,
      explanation: { reasons: [], matched_skills: [], missing_skills: [], matched_preferences: [], contributions: {} },
    })
    routeGets(api, { '/students/me/recommendations': { items: [item(1), item(2)], cold_start: false, reason: null } })
    const finish = []
    api.put.mockImplementation(() => new Promise((resolve) => finish.push(resolve)))
    renderPage(<Recommendations />, student)
    const [first, second] = await screen.findAllByRole('button', { name: 'Save' })
    await userEvent.click(first)
    await userEvent.click(second)
    await act(async () => finish[1]({}))
    // Save shows its result at once; "Not interested" waits for the request of its own card
    expect(first).toHaveTextContent('Saved')
    const [firstHide, secondHide] = screen.getAllByRole('button', { name: 'Not interested' })
    expect(firstHide).toBeDisabled()
    expect(secondHide).toBeEnabled()
  })
})

const requested = () => api.get.mock.calls.filter(([url]) => url === '/internships').at(-1)[1].params

describe('search', () => {
  const searching = (data) => routeGets(api, { '/meta/options': options, '/internships': data })

  it('drops values in the URL that the API would refuse (L40)', async () => {
    searching(page([listing(1)]))
    renderPage(<Search />, { ...student, route: '/s?page=abc&sort=oops&work_mode=moon&category_id=x&max_duration=99&min_stipend=-5' })
    await screen.findByText('Posting 1')
    expect(requested()).toEqual({ page: 1, size: 10 })
  })

  it('offers the first page when the page in the URL has no results (L40)', async () => {
    searching(page([], { page: 99, total: 3 }))
    renderPage(<Search />, { ...student, route: '/s?page=99' })
    await userEvent.click(await screen.findByRole('button', { name: 'Go to the first page' }))
    expect(requested().page).toBe(1)
  })

  it('updates the search box when the URL changes (L41)', () => {
    searching(page([listing(1)]))
    render(
      <MemoryRouter initialEntries={['/s?q=python']}>
        <Search />
        <Spy />
      </MemoryRouter>,
    )
    const box = screen.getByLabelText('Search title, description or company')
    expect(box).toHaveValue('python')
    act(() => { router.navigate('/s') })
    expect(box).toHaveValue('')
  })

  it('shows the skill filter after a reload (L42)', async () => {
    searching(page([listing(1)]))
    renderPage(<Search />, { ...student, route: '/s?skill_id=7&skill_name=React' })
    expect(await screen.findByRole('button', { name: 'Remove React' })).toBeInTheDocument()
    expect(requested()).toEqual({ page: 1, size: 10, skill_id: '7' })
  })

  it('applies the stipend on Enter and keeps the page when it did not change (L43)', async () => {
    searching(page([listing(1)], { total: 30, page: 2 }))
    renderPage(<Search />, { ...student, route: '/s?page=2' })
    await screen.findByText('Posting 1')
    screen.getByLabelText('Stipend at least (₹)').focus()
    await userEvent.tab()
    expect(screen.getByTestId('location').textContent).toBe('/s?page=2')
    await userEvent.type(screen.getByLabelText('Stipend at least (₹)'), '5000{Enter}')
    await waitFor(() => expect(requested()).toEqual({ page: 1, size: 10, min_stipend: '5000' }))
  })

  it('scrolls to the top on the next page (L44)', async () => {
    searching(page([listing(1)], { total: 30 }))
    renderPage(<Search />, student)
    await userEvent.click(await screen.findByRole('button', { name: 'Next' }))
    expect(window.scrollTo).toHaveBeenCalledWith({ top: 0, behavior: 'instant' })
  })

  it('keeps a save error in view (L39)', async () => {
    searching(page([listing(1)]))
    api.put.mockRejectedValue({ status: 500, code: 'X', message: 'Could not save.' })
    renderPage(<Search />, student)
    await userEvent.click(await screen.findByRole('button', { name: 'Save' }))
    expect((await screen.findByRole('alert')).parentElement).toHaveClass('sticky')
  })
})

describe('student pages', () => {
  it('goes to the search page from "Back" on a direct link (L47)', async () => {
    routeGets(api, {
      '/internships/1/skill-gap': { matched_required: [], missing_required: [], matched_preferred: [], missing_preferred: [] },
      '/internships/1': {
        ...listing(1), description: 'About.', eligible_degrees: [], eligible_branches: [], eligible_years: [],
        min_cgpa: null, explanation: null, start_date: null, openings: 1,
      },
    })
    renderPage(<InternshipDetail />, { ...student, route: '/student/internships/1', path: '/student/internships/:id' })
    await userEvent.click(await screen.findByRole('button', { name: '← Back' }))
    expect(screen.getByTestId('location').textContent).toBe('/student/internships')
  })

  it('counts every application on the dashboard, not only the first 100 (L51)', async () => {
    const apps = (from, n) => Array.from({ length: n }, (_, i) => ({ id: from + i, status: 'applied' }))
    api.get.mockImplementation((url, config) => {
      const data = {
        '/students/me/profile': { completeness: {}, cgpa: null, resume: null },
        '/students/me/recommendations': { items: [], reason: null },
        '/students/me/skill-gap': { skills: [], based_on: 0 },
        '/students/me/applications': config?.params?.page === 2
          ? { items: apps(100, 30), total: 130 } : { items: apps(0, 100), total: 130 },
      }[url]
      return Promise.resolve({ data })
    })
    renderPage(<StudentDashboard />, student)
    expect(await screen.findByText('130')).toBeInTheDocument()
  })
})

describe('api client', () => {
  it('reports the end of a session only for the token in use (H16, M28)', async () => {
    const real = await vi.importActual('../api/client.js')
    const ended = vi.fn()
    real.setUnauthorizedHandler(ended)
    const refuse = (code, status) => (config) =>
      Promise.reject(Object.assign(new Error(code), { config, response: { status, data: { error: { code } } } }))
    localStorage.setItem(SESSION_KEY, 'new')
    // An answer that arrives after another account's token has replaced the one it was sent with
    real.default.defaults.adapter = (config) => {
      localStorage.setItem(SESSION_KEY, 'newer')
      return refuse('UNAUTHENTICATED', 401)(config)
    }
    await expect(real.default.get('/x')).rejects.toMatchObject({ status: 401 })
    expect(ended).not.toHaveBeenCalled()
    real.default.defaults.adapter = refuse('ACCOUNT_DEACTIVATED', 403)
    await expect(real.default.get('/x')).rejects.toMatchObject({ code: 'ACCOUNT_DEACTIVATED' })
    expect(ended).toHaveBeenCalledOnce()
    real.default.defaults.adapter = refuse('FORBIDDEN', 403)
    await expect(real.default.get('/x')).rejects.toMatchObject({ code: 'FORBIDDEN' })
    expect(ended).toHaveBeenCalledOnce()
    delete real.default.defaults.adapter
    real.setUnauthorizedHandler(() => {})
  })
})
