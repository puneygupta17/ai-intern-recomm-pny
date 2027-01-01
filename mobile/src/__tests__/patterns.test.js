/** The interface patterns of mobile design §3.2: what they show, and what they must not do. */
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native'
import { performAndroidHapticsAsync } from 'expo-haptics'
import * as SecureStore from 'expo-secure-store'
import { Text } from 'react-native'

import api from '../api/client'
import { clearSession } from '../api/session'
import Login from '../app/(auth)/login'
import Home from '../app/(tabs)/index'
import Matches from '../app/(tabs)/matches'
import Search from '../app/(tabs)/search'
import InternshipDetail from '../app/internship/[id]'
import { Roll, rubberBand } from '../components/motion'
import Select from '../components/Select'
import { addRecent, clearRecent } from '../recent'
import { distance, matching, suggestions } from '../utils/suggest'

jest.mock('expo-router', () => ({ router: { push: jest.fn(), navigate: jest.fn() }, useFocusEffect: jest.fn(), useLocalSearchParams: () => ({ id: '7' }) }))
jest.mock('expo-web-browser', () => ({ openBrowserAsync: jest.fn() }))
jest.mock('../context/AuthContext', () => ({ useAuth: () => ({ user: { full_name: 'Asha Rao' }, login: jest.fn() }) }))
jest.mock('../api/client', () => ({ __esModule: true, default: { get: jest.fn(), post: jest.fn(), put: jest.fn(), delete: jest.fn() } }))

const python = { id: 1, name: 'Python', skill_type: 'technical' }
const sql = { id: 2, name: 'SQL', skill_type: 'technical' }
const posting = (extra) => ({
  id: 7, title: 'Data Intern', company: { id: 1, name: 'Acme' }, category: { id: 2, name: 'Data' }, work_mode: 'onsite', city: { id: 1, name: 'Pune' },
  stipend_monthly: 15000, duration_months: 3, deadline: '2027-02-20', source: 'recruiter', external_url: null, location_text: null, required_skills: [python],
  description: 'Work with data.', preferred_skills: [], openings: 2, start_date: '2027-03-01', min_cgpa: null, eligible_degrees: [], eligible_branches: [],
  eligible_years: [], eligibility: { eligible: true, reasons: [] }, saved: false, applied: false, explanation: null, ...extra,
})
const explanation = {
  reasons: [{ component: 'skill', text: 'First reason.', value: 1 }, { component: 'semantic', text: 'Second reason.', value: 1 }],
  matched_skills: [python], missing_skills: [sql], matched_preferences: [], contributions: { skill: 0.4, semantic: 0.2 },
}
const rec = (id, title) => ({ rank: id, score: 0.6, score_percent: 60, internship: posting({ id, title }), explanation, saved: false })
const gap = { matched_required: [python], missing_required: [], matched_preferred: [], missing_preferred: [] }
const profile = { skills: [], interests: [{ id: 2, name: 'Data' }], preferred_cities: [{ id: 1, name: 'Pune' }], cgpa: 8, resume: null, completeness: {} }

let routes
const press = async (name) => { await fireEvent.press(screen.getByRole('button', { name })) }
const lastSearch = () => api.get.mock.calls.filter(([path]) => path === '/internships').at(-1)[1].params

beforeEach(async () => {
  jest.clearAllMocks()
  await clearRecent()
  routes = {
    '/internships/7': posting(), '/internships/7/skill-gap': gap, '/students/me/profile': profile,
    '/meta/options': { degrees: [], branches: [], categories: [{ id: 2, name: 'Data' }], cities: [{ id: 1, name: 'Pune' }], work_modes: ['remote'] },
    '/skills': { items: [python, sql], total: 2 },
    '/internships': ({ q }) => (q === 'pyhton' ? { items: [], total: 0 } : { items: [posting()], total: 1 }),
    '/students/me/recommendations': { items: [rec(1, 'First'), rec(2, 'Second')], reason: null, cold_start: false },
    '/students/me/skill-gap': { skills: [], based_on: 0 }, '/students/me/applications': { items: [], total: 0 },
  }
  api.get.mockImplementation((path, config) => {
    const answer = routes[path]
    if (!answer) return Promise.reject({ status: 404, message: 'Not found.' })
    return Promise.resolve({ data: typeof answer === 'function' ? answer(config.params) : answer })
  })
  api.put.mockResolvedValue({})
  api.delete.mockResolvedValue({})
})

describe('forgiving search', () => {
  test('counts a swapped pair of letters as one mistake', () => {
    expect([distance('pyhton', 'python'), distance('data', 'data'), distance('reac', 'react')]).toEqual([1, 0, 1])
  })

  test('suggests known words, and the words of a phrase on their own', () => {
    const names = ['Python', 'React', 'Machine Learning', 'SQL']
    expect(suggestions('Pyhton', names)).toEqual(['python'])
    expect(suggestions('machne lerning', names)).toEqual(['machine learning', 'machine', 'learning'])
    expect(suggestions('python', names)).toEqual([]) // spelled correctly: nothing better to offer
    expect(suggestions('sqk', names)).toEqual([]) // too short to guess
  })

  test('a list is searched by part of a name, or by one spelled nearly like it', () => {
    const cities = ['Bengaluru', 'Pune', 'Navi Mumbai'].map((label) => ({ label }))
    expect(matching(cities, 'mum').map((x) => x.label)).toEqual(['Navi Mumbai'])
    expect(matching(cities, 'bangaluru').map((x) => x.label)).toEqual(['Bengaluru'])
  })

  test('a typo offers the right word, and a tap searches for it', async () => {
    await render(<Search />)
    await fireEvent.changeText(screen.getByLabelText('Search title, description or company'), 'pyhton')
    await fireEvent.press(await screen.findByRole('button', { name: 'Search for python' }))
    expect(await screen.findByText('1 result')).toBeTruthy()
    expect(lastSearch()).toMatchObject({ q: 'python' })
  })
})

test('quick filters come from the student’s preferences, and a second tap removes one', async () => {
  await render(<Search />)
  await fireEvent.press(await screen.findByRole('checkbox', { name: 'Only Pune' }))
  await waitFor(() => expect(lastSearch()).toMatchObject({ city_id: 1 }))
  await fireEvent.press(screen.getByRole('checkbox', { name: 'Only Pune' }))
  await waitFor(() => expect(lastSearch()).not.toHaveProperty('city_id'))
})

test('the filter panel previews how many internships it will show', async () => {
  await render(<Search />)
  await screen.findByText('1 result')
  await press('Filters, 0 active')
  await press('Show 1 result')
  expect(screen.queryByRole('button', { name: 'Show 1 result' })).toBeNull()
})

test('a long list can be searched, a short one has no search field', async () => {
  const options = Array.from({ length: 12 }, (_, n) => ({ value: n, label: n === 11 ? 'Pune' : `Place ${n}` }))
  const onChange = jest.fn()
  const view = await render(<Select label="City" options={options} onChange={onChange} />)
  await press('City: Any')
  await fireEvent.changeText(screen.getByLabelText('Find in city'), 'pun')
  expect(screen.getAllByRole('radio')).toHaveLength(1)
  await fireEvent.press(screen.getByRole('radio', { name: 'Pune' }))
  expect(onChange).toHaveBeenCalledWith(11)
  await view.rerender(<Select label="City" options={options.slice(0, 3)} onChange={onChange} />)
  await press('City: Any')
  expect(screen.queryByLabelText('Find in city')).toBeNull()
})

describe('internship page', () => {
  test('shows the stipend with its total, and never invents one', async () => {
    const view = await render(<InternshipDetail />)
    expect(await screen.findByText('₹15,000/month')).toBeTruthy()
    expect(screen.getByText('₹45,000 in total for 3 months')).toBeTruthy()
    await view.unmount()
    routes['/internships/7'] = posting({ source: 'greenhouse', stipend_monthly: null, duration_months: null, external_url: 'https://jobs.example/7' })
    await render(<InternshipDetail />)
    expect(await screen.findByText('Stipend not listed')).toBeTruthy()
  })

  test('Save changes before the server answers, and goes back if it refuses', async () => {
    await render(<InternshipDetail />)
    await screen.findByText('Data Intern')
    let refuse
    api.put.mockReturnValue(new Promise((_, reject) => { refuse = reject }))
    const tap = (name) => act(async () => { screen.getByRole('button', { name }).props.onClick({ stopPropagation() {} }) }) // does not wait for the answer
    await tap('Save this internship')
    expect(screen.getByText('Saved')).toBeTruthy()
    await tap('Saved. Unsave this internship') // ignored: the first tap is still on its way
    expect(api.delete).not.toHaveBeenCalled()
    await act(async () => refuse({ status: 0, message: 'Cannot reach the server.' }))
    expect(screen.getByText('Save')).toBeTruthy()
    expect(screen.getByText(/Cannot reach the server/)).toBeTruthy()
  })
})

test('only the best match is open at first; another card grows when asked', async () => {
  await render(<Matches />)
  await screen.findByText('Second')
  expect(screen.getAllByText('• First reason.')).toHaveLength(2)
  expect(screen.getAllByText('• Second reason.')).toHaveLength(1)
  await press('Skills and reasons: Second')
  expect(screen.getAllByText('• Second reason.')).toHaveLength(2)
})

describe('recently viewed', () => {
  test('an opened internship appears on Home', async () => {
    const view = await render(<InternshipDetail />)
    await screen.findByText('Data Intern')
    await view.unmount()
    await render(<Home />)
    expect(await screen.findByRole('button', { name: 'Data Intern, Acme, viewed recently' })).toBeTruthy()
  })

  test('keeps the last five, each once, and a logout deletes them', async () => {
    for (const id of [1, 2, 3, 4, 5, 6, 3]) await addRecent(posting({ id }))
    expect(JSON.parse(await SecureStore.getItemAsync('recently_viewed')).map((x) => x.id)).toEqual([3, 6, 5, 4, 2])
    await clearSession()
    expect(await SecureStore.getItemAsync('recently_viewed')).toBeNull()
  })

  test('an internship that no longer exists is removed', async () => {
    await addRecent(posting())
    delete routes['/internships/7']
    await render(<InternshipDetail />)
    await screen.findByText('Internship not found')
    await waitFor(async () => expect(await SecureStore.getItemAsync('recently_viewed')).toBe('[]'))
  })
})

test('an e-mail address is checked when the field is left, not while typing', async () => {
  await render(<Login />)
  const email = screen.getByLabelText('Email')
  await fireEvent.changeText(email, 'asha@')
  expect(screen.queryByText(/Enter a full address/)).toBeNull()
  await fireEvent(email, 'blur')
  expect(screen.getByText(/Enter a full address/)).toBeTruthy()
  await fireEvent.changeText(email, 'asha@example.com')
  expect(screen.queryByText(/Enter a full address/)).toBeNull()
})

test('a drag past the edge gives less and less, and has a limit', () => {
  expect(rubberBand(0)).toBe(0)
  expect(rubberBand(48)).toBe(24)
  expect(rubberBand(10000)).toBeLessThan(48)
})

describe('touch feedback', () => {
  test('a tap on Save ticks, and a sent application confirms', async () => {
    api.post.mockResolvedValue({ data: { id: 1 } })
    await render(<InternshipDetail />)
    await screen.findByText('Data Intern')
    await press('Save this internship')
    expect(performAndroidHapticsAsync).toHaveBeenLastCalledWith('context-click')
    await press('Apply')
    await press('Send application')
    await screen.findByText('Application sent')
    expect(performAndroidHapticsAsync).toHaveBeenLastCalledWith('confirm')
  })

  test('a phone that cannot do it causes no error', async () => {
    performAndroidHapticsAsync.mockRejectedValueOnce(new Error('not supported'))
    await render(<InternshipDetail />)
    await screen.findByText('Data Intern')
    await press('Save this internship')
    expect(await screen.findByText('Saved')).toBeTruthy()
  })
})

test('a rolling number shows the new value as one text, with nothing left of the old one', async () => {
  const draw = (n) => <Text>{`${n} results`}</Text>
  const view = await render(<Roll value={9}>{draw}</Roll>)
  await view.rerender(<Roll value={12}>{draw}</Roll>)
  expect(screen.getByText('12 results')).toBeTruthy()
  expect(screen.queryByText('9 results')).toBeNull()
})
