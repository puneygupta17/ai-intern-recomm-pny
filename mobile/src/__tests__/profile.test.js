/** Profile screens: education checks, skill payloads, preferences dates, resume upload and confirm, account deletion. */
import { fireEvent, render, screen, waitFor } from '@testing-library/react-native'
import * as DocumentPicker from 'expo-document-picker'

import api from '../api/client'
import Account from '../app/profile/account'
import Education from '../app/profile/education'
import Preferences from '../app/profile/preferences'
import Resume from '../app/profile/resume'
import Skills from '../app/profile/skills'

const mockLogout = jest.fn()
let mockPickerProps = null
jest.mock('../api/client', () => ({ __esModule: true, default: { get: jest.fn(), put: jest.fn(), post: jest.fn(), delete: jest.fn() } }))
jest.mock('../context/AuthContext', () => ({ useAuth: () => ({ user: { full_name: 'Asha Rao', email: 'asha@example.com' }, logout: mockLogout }) }))
jest.mock('expo-document-picker', () => ({ getDocumentAsync: jest.fn() }))
jest.mock('expo-web-browser', () => ({ openBrowserAsync: jest.fn() }))
jest.mock('@react-native-community/datetimepicker', () => ({
  __esModule: true,
  default: (props) => {
    mockPickerProps = props
    return null
  },
}))

const PYTHON = { id: 1, name: 'Python', skill_type: 'technical' }
const SQL = { id: 2, name: 'SQL', skill_type: 'technical' }
const REACT = { id: 3, name: 'React', skill_type: 'technical' }
const PROFILE = {
  institution: 'Test University', degree: { id: 1, name: 'B.Tech' }, branch: null, year_of_study: 3, graduation_year: 2028, cgpa: 8.1,
  skills: [{ skill: PYTHON, proficiency: 'advanced', source: 'manual' }, { skill: SQL, proficiency: null, source: 'resume' }],
  interests: [{ id: 5, name: 'Data' }], preferred_cities: [], work_mode: 'any', min_stipend: null, preferred_duration_months: null,
  available_from: null, resume: null, completeness: { has_skills: true, has_interests: true, has_education: true },
}
const OPTIONS = { degrees: [{ id: 1, name: 'B.Tech' }], branches: [{ id: 4, name: 'CSE' }], categories: [{ id: 5, name: 'Data' }, { id: 6, name: 'Web' }],
  cities: [{ id: 7, name: 'Pune' }], work_modes: ['onsite'] }
const RESUME = { original_filename: 'cv.pdf', size_bytes: 2048, page_count: 1, uploaded_at: '2026-12-24T10:00:00Z' }

const press = async (element) => { await fireEvent.press(element) }
const type = async (label, text) => { await fireEvent.changeText(screen.getByLabelText(label), text) }

beforeEach(() => {
  jest.clearAllMocks()
  mockPickerProps = null
  api.get.mockImplementation(async (path) => ({ data: path === '/meta/options' ? OPTIONS : path === '/skills' ? { items: [REACT] } : PROFILE }))
  api.put.mockResolvedValue({ data: PROFILE })
})

describe('education', () => {
  test.each([['11', '2028'], ['-1', '2028'], ['8.x', '2028'], ['8', '1999'], ['8', '2101'], ['8', '20.5']])(
    'CGPA %s with graduation year %s is not sent', async (cgpa, year) => {
      await render(<Education />)
      await screen.findByLabelText('CGPA (out of 10)')
      await type('CGPA (out of 10)', cgpa)
      await type('Graduation year', year)
      await press(screen.getByText('Save education'))
      expect(api.put).not.toHaveBeenCalled()
    })

  test('sends numbers, and null for an empty field', async () => {
    await render(<Education />)
    await screen.findByLabelText('CGPA (out of 10)')
    await type('CGPA (out of 10)', '8,25')
    await type('Graduation year', '')
    await type('Institution', '  ')
    await press(screen.getByText('Save education'))
    expect(await screen.findByText('Education saved.')).toBeTruthy()
    expect(api.put).toHaveBeenCalledWith('/students/me/profile',
      { institution: null, degree_id: 1, branch_id: null, year_of_study: 3, graduation_year: null, cgpa: 8.25 })
  })
})

describe('skills', () => {
  test('removing one sends the rest', async () => {
    await render(<Skills />)
    await press(await screen.findByLabelText('Remove SQL'))
    await waitFor(() => expect(api.put).toHaveBeenCalledWith('/students/me/skills', { skills: [{ skill_id: 1, proficiency: 'advanced' }] }))
  })

  test('adding one keeps the others and their proficiency', async () => {
    await render(<Skills />)
    await screen.findByLabelText('Add a skill')
    await type('Add a skill', 'reactjs')
    await press(await screen.findByLabelText('Add React'))
    await waitFor(() => expect(api.put).toHaveBeenCalledWith('/students/me/skills',
      { skills: [{ skill_id: 1, proficiency: 'advanced' }, { skill_id: 2, proficiency: null }, { skill_id: 3, proficiency: null }] }))
  })
})

test('preferences: the chosen day is saved as it was picked, in local time', async () => {
  await render(<Preferences />)
  await press(await screen.findByText('Choose a date'))
  const { act } = require('@testing-library/react-native')
  await act(async () => mockPickerProps.onValueChange({}, new Date(2027, 1, 1, 0, 30)))
  await press(screen.getByText('Web'))
  await type('Minimum stipend (₹/month)', '15,000')
  await press(screen.getByText('Save preferences'))
  await screen.findByText('Preferences saved.')
  expect(api.put).toHaveBeenCalledWith('/students/me/preferences', { interest_category_ids: [5, 6], preferred_city_ids: [], work_mode: 'any',
    min_stipend: 15000, preferred_duration_months: null, available_from: '2027-02-01' })
})

describe('resume', () => {
  const pick = (file) => DocumentPicker.getDocumentAsync.mockResolvedValue({ canceled: false, assets: [{ uri: 'file:///cv.pdf', name: 'cv.pdf', size: 2048, ...file }] })

  test.each([[{ name: 'cv.docx' }, 'Please choose a PDF file.'], [{ size: 5 * 1024 * 1024 + 1 }, 'The file is larger than 5 MB.']])(
    'refuses %j without uploading', async (file, message) => {
      pick(file)
      await render(<Resume />)
      await press(await screen.findByText('Upload resume'))
      expect(await screen.findByText(message)).toBeTruthy()
      expect(api.post).not.toHaveBeenCalled()
    })

  test('adds only the confirmed new skills', async () => {
    pick({})
    api.post.mockResolvedValueOnce({ data: { resume: RESUME, extracted_skills: [PYTHON, REACT, { id: 9, name: 'Go', skill_type: 'technical' }] } })
    api.post.mockResolvedValueOnce({ data: { ...PROFILE, resume: RESUME } })
    await render(<Resume />)
    await press(await screen.findByText('Upload resume'))
    await press(await screen.findByLabelText('Go')) // untick
    expect(screen.getByText('Python (already on profile)')).toBeTruthy()
    expect(api.post).toHaveBeenCalledTimes(1)
    expect(api.post.mock.calls[0][0]).toBe('/students/me/resume')
    expect(api.post.mock.calls[0][1]).toBeInstanceOf(FormData)
    await press(screen.getByText('Add 1 skill'))
    expect(await screen.findByText('1 skill added to your profile.')).toBeTruthy()
    expect(api.post).toHaveBeenLastCalledWith('/students/me/resume/confirm', { skill_ids: [3] })
  })
})

describe('account deletion', () => {
  async function submit() {
    await render(<Account />)
    await press(screen.getByText('Delete my account'))
    await type('Password', 'secret-password')
    await press(screen.getByText('Delete permanently'))
  }

  test('a wrong password shows the error and stays logged in', async () => {
    api.post.mockRejectedValue({ status: 401, code: 'INVALID_CREDENTIALS', message: 'Incorrect email or password.' })
    await submit()
    expect(await screen.findByText('Incorrect email or password.')).toBeTruthy()
    expect(mockLogout).not.toHaveBeenCalled()
  })

  test('success logs out without calling the server again', async () => {
    api.post.mockResolvedValue({ data: null })
    await submit()
    await waitFor(() => expect(mockLogout).toHaveBeenCalledWith({ onServer: false }))
    expect(api.post).toHaveBeenCalledWith('/students/me/delete-account', { password: 'secret-password' })
  })
})
