import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native'
import * as WebBrowser from 'expo-web-browser'
import { Alert as Dialog } from 'react-native'

import api from '../api/client'
import Applications from '../app/(tabs)/applications'
import Matches from '../app/(tabs)/matches'
import Search from '../app/(tabs)/search'
import InternshipDetail from '../app/internship/[id]'

let mockParams = {}
jest.mock('expo-router', () => ({
  router: { push: jest.fn(), navigate: jest.fn() },
  useFocusEffect: jest.fn(),
  useLocalSearchParams: () => mockParams,
}))
jest.mock('expo-web-browser', () => ({ openBrowserAsync: jest.fn(() => Promise.resolve({})) }))
jest.mock('react-native-safe-area-context', () => ({ useSafeAreaInsets: () => ({ top: 0, bottom: 0, left: 0, right: 0 }) }))
jest.mock('../api/client', () => ({ __esModule: true, default: { get: jest.fn(), post: jest.fn(), put: jest.fn(), delete: jest.fn() } }))

const python = { id: 1, name: 'Python', skill_type: 'technical' }
const sql = { id: 2, name: 'SQL', skill_type: 'technical' }
const posting = (extra) => ({
  id: 7, title: 'Data Intern', company: { id: 1, name: 'Acme' }, category: { id: 2, name: 'Data' }, work_mode: 'onsite',
  city: { id: 1, name: 'Pune' }, stipend_monthly: 15000, duration_months: 3, deadline: '2027-02-20', source: 'recruiter',
  external_url: null, location_text: null, required_skills: [python], ...extra,
})
const explanation = {
  reasons: [{ component: 'skill', text: 'You have 1 of 1 required skills.', value: 1 }], matched_skills: [python], missing_skills: [sql],
  matched_preferences: [], components: {}, weights: {}, contributions: { skill: 0.4, semantic: 0.2 },
}
const detail = (extra) => posting({
  description: 'Work with data.', preferred_skills: [], openings: 2, start_date: '2027-03-01', min_cgpa: null, eligible_degrees: [],
  eligible_branches: [], eligible_years: [], eligibility: { eligible: true, reasons: [] }, saved: false, applied: false,
  application_id: null, explanation, ...extra,
})
const gap = { matched_required: [python], missing_required: [], matched_preferred: [], missing_preferred: [sql] }

function serve(routes) {
  api.get.mockImplementation((path, config) => {
    const answer = routes[path]
    if (answer === undefined) return Promise.reject({ status: 404, code: 'NOT_FOUND', message: `no mock for ${path}`, details: null })
    return Promise.resolve({ data: typeof answer === 'function' ? answer(config?.params) : answer })
  })
}
const press = async (name) => { await fireEvent.press(screen.getByRole('button', { name })) }

beforeEach(() => {
  jest.clearAllMocks()
  mockParams = { id: '7', source: 'search' }
  api.post.mockResolvedValue({ data: { id: 99 } })
  api.put.mockResolvedValue({})
  api.delete.mockResolvedValue({})
})

describe('internship detail', () => {
  const show = async (extra) => {
    serve({ '/internships/7': detail(extra), '/internships/7/skill-gap': gap })
    await render(<InternshipDetail />)
    await screen.findByText('Data Intern')
  }

  test('applies once with the cover note and source, even on a double tap', async () => {
    await show()
    expect(screen.getByText('60% match')).toBeTruthy()
    expect(api.get).toHaveBeenCalledWith('/internships/7', expect.objectContaining({ params: { source: 'search' } }))
    await press('Apply')
    expect(api.post).not.toHaveBeenCalled() // Apply only opens the sheet
    await fireEvent.changeText(screen.getByLabelText('Cover note (optional)'), '  Hello  ')
    let finish
    api.post.mockReturnValue(new Promise((resolve) => { finish = resolve }))
    const button = screen.getByRole('button', { name: 'Send application' })
    await act(async () => { button.props.onClick({ stopPropagation() {} }); button.props.onClick({ stopPropagation() {} }) }) // before a redraw
    await act(async () => finish({ data: { id: 99 } }))
    expect(api.post).toHaveBeenCalledTimes(1)
    expect(api.post).toHaveBeenCalledWith('/internships/7/applications', { cover_note: 'Hello' }, { params: { source: 'search' } })
    expect(screen.getByText('Application sent')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Apply' })).toBeNull()
    expect(screen.getByRole('button', { name: 'Track your application' })).toBeTruthy()
  })

  test('shows a refused application and lets the student try again', async () => {
    await show()
    api.post.mockRejectedValue({ status: 409, code: 'CLOSED', message: 'This internship is closed.', details: null })
    await press('Apply')
    await press('Send application')
    expect(screen.getByText(/This internship is closed/)).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Apply' })).toBeEnabled()
  })

  test('an ineligible student sees the reason and cannot apply', async () => {
    await show({ eligibility: { eligible: false, reasons: [{ rule: 'CGPA', message: 'Minimum CGPA is 8.' }] } })
    expect(screen.getByText(/Not eligible: Minimum CGPA is 8\. Applying is disabled/)).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Apply' })).toBeDisabled()
    expect(screen.queryByLabelText('Cover note (optional)')).toBeNull()
  })

  test('an imported posting opens its own page and invents no stipend or eligibility', async () => {
    await show({ source: 'himalayas', external_url: 'https://jobs.example/7', stipend_monthly: null, duration_months: null, deadline: null })
    expect(screen.getByText(/Eligibility not listed, check the listing on Himalayas/)).toBeTruthy()
    expect(screen.queryByText(/₹|Starts/)).toBeNull()
    await press(/Apply on Himalayas/)
    expect(WebBrowser.openBrowserAsync).toHaveBeenCalledWith('https://jobs.example/7')
    expect(api.post).not.toHaveBeenCalled()
  })

  test('a removed internship says so', async () => {
    serve({})
    await render(<InternshipDetail />)
    expect(await screen.findByText('Internship not found')).toBeTruthy()
  })
})

describe('recommendations', () => {
  const rec = (id, title) => ({ rank: id, score: 0.6, score_percent: 60, internship: posting({ id, title }), explanation, saved: false })
  const recs = (items, reason = null) => ({ items, reason, cold_start: true, model_version: 'v', generated_at: '' })

  test('dismiss removes the card and undo puts it back in the same place', async () => {
    serve({ '/students/me/recommendations': recs([rec(1, 'First'), rec(2, 'Second')]) })
    await render(<Matches />)
    await screen.findByText(/^2 recommended/)
    await press('Hide First, not interested')
    expect(api.post).toHaveBeenCalledWith('/internships/1/dismiss', {}, { params: { source: 'recommendation' } })
    expect(screen.getByText(/^1 recommended/)).toBeTruthy()
    await press('Undo')
    expect(api.delete).toHaveBeenCalledWith('/internships/1/dismiss')
    expect(screen.getAllByRole('button', { name: /^View and apply/ }).map((b) => b.props.accessibilityLabel))
      .toEqual(['View and apply: First', 'View and apply: Second'])
  })

  test.each([['PROFILE_INCOMPLETE', /Complete your profile to get/], ['NO_ELIGIBLE_INTERNSHIPS', /No open internships match/]])('explains an empty list: %s', async (reason, text) => {
    serve({ '/students/me/recommendations': recs([], reason) })
    await render(<Matches />)
    expect(await screen.findByText(text)).toBeTruthy()
  })
})

describe('applications', () => {
  const app = (status) => ({ id: 5, internship: posting(), status, cover_note: null, applied_at: '2027-01-02T10:00:00Z',
    history: [{ from_status: null, to_status: 'applied', changed_at: '2027-01-02T10:00:00Z', note: null }] })
  const page = (items) => ({ items, total: items.length, page: 1, size: 20 })

  test('withdraw asks first, then updates the status', async () => {
    const dialog = jest.spyOn(Dialog, 'alert').mockImplementation(() => {})
    serve({ '/students/me/applications': page([app('applied')]) })
    await render(<Applications />)
    await screen.findByText('Data Intern')
    await press('Withdraw from Data Intern')
    expect(api.post).not.toHaveBeenCalled()
    api.post.mockResolvedValue({ data: app('withdrawn') })
    await act(async () => { await dialog.mock.calls[0][2][1].onPress() })
    expect(api.post).toHaveBeenCalledWith('/applications/5/withdraw')
    expect(screen.getByText('Withdrawn')).toBeTruthy()
    expect(screen.queryByRole('button', { name: /^Withdraw/ })).toBeNull()
  })

  test('a shortlisted application cannot be withdrawn', async () => {
    serve({ '/students/me/applications': page([app('shortlisted')]) })
    await render(<Applications />)
    await screen.findByText('Shortlisted')
    expect(screen.queryByRole('button', { name: /^Withdraw/ })).toBeNull()
  })
})

describe('search', () => {
  const listing = (id) => posting({ id, title: `Role ${id}`, eligibility: { eligible: true, reasons: [] }, saved: false, applied: false })
  const lastSearch = () => api.get.mock.calls.filter(([path]) => path === '/internships').at(-1)[1].params

  beforeEach(() => serve({
    '/meta/options': { degrees: [], branches: [], categories: [{ id: 2, name: 'Data' }], cities: [{ id: 1, name: 'Pune' }], work_modes: ['remote'] },
    '/internships': ({ page, size }) => ({ items: Array.from({ length: 12 }, (_, k) => listing(k + 1)).slice((page - 1) * size, page * size), total: 12, page, size }),
  }))

  test('sends the query and filters, and clears them', async () => {
    await render(<Search />)
    await screen.findByText('12 results')
    await fireEvent.changeText(screen.getByLabelText('Search title, description or company'), ' data ')
    await press('Filters, 0 active')
    await press('Category: Any')
    await fireEvent.press(screen.getByRole('radio', { name: 'Data' }))
    const stipend = screen.getByLabelText('Stipend at least (₹)')
    await fireEvent.changeText(stipend, '10,000')
    await fireEvent(stipend, 'endEditing')
    await fireEvent.press(screen.getByRole('checkbox', { name: /^Only internships/ }))
    await waitFor(() => expect(lastSearch()).toEqual({ q: 'data', category_id: 2, min_stipend: '10000', eligible_only: true, page: 1, size: 10 }))
    await press('Clear filters')
    await waitFor(() => expect(lastSearch()).toEqual({ page: 1, size: 10 }))
  })

  test('opens with the category chosen under "Browse by field"', async () => {
    mockParams = { category: '2', at: '1' }
    await render(<Search />)
    expect(await screen.findByText('12 results in Data')).toBeTruthy()
    expect(lastSearch()).toEqual({ category_id: 2, page: 1, size: 10 })
    await press('Filters, 1 active')
    await press('Clear filters')
    await waitFor(() => expect(lastSearch()).toEqual({ page: 1, size: 10 }))
  })

  test('Load more adds the next page', async () => {
    await render(<Search />)
    await screen.findByText('Role 1')
    expect(screen.queryByText('Role 11')).toBeNull()
    await press('Load more')
    expect(await screen.findByText('Role 12')).toBeTruthy()
    expect(screen.getByText('Role 1')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Load more' })).toBeNull()
  })
})
