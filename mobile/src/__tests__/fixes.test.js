/** Fixes from the break test of 1 Jan 2027 (reports/break_test_2027-01-01.md). */
import { act, fireEvent, render, screen } from '@testing-library/react-native'
import axios, { AxiosError } from 'axios'
import * as DocumentPicker from 'expo-document-picker'
import { Directory, File } from 'expo-file-system'
import * as SecureStore from 'expo-secure-store'
import { Linking } from 'react-native'

import api, { REFRESH_TIMEOUT, renewSession, setSessionEndedHandler } from '../api/client'
import { clearSession, getAccessToken, getRefreshToken, saveSession } from '../api/session'
import { redirectSystemPath } from '../app/+native-intent'
import RootLayout from '../app/_layout'
import Register from '../app/(auth)/register'
import Search from '../app/(tabs)/search'
import InternshipDetail from '../app/internship/[id]'
import Resume from '../app/profile/resume'
import { AuthProvider } from '../context/AuthContext'

let mockParams = {}
jest.mock('expo-router', () => {
  function Stack() { return null }
  Stack.Protected = function Protected() { return null }
  Stack.Screen = function Screen() { return null }
  return { router: { push: jest.fn(), navigate: jest.fn() }, useFocusEffect: jest.fn(), useLocalSearchParams: () => mockParams, Stack, ThemeProvider: ({ children }) => children, DarkTheme: { colors: {} }, DefaultTheme: { colors: {} } }
})
jest.mock('expo-status-bar', () => ({ StatusBar: () => null }))
jest.mock('expo-document-picker', () => ({ getDocumentAsync: jest.fn() }))

const realAdapter = { axios: axios.defaults.adapter, api: api.defaults.adapter }
const renewed = { access_token: 'new', refresh_token: 'r2', user: { id: 1, role: 'student' } }
const ended = jest.fn()
let onRefresh // answers POST /auth/refresh
let onRequest // answers every other request
let calls // every request made through `api`

const reply = (config, status, data) => {
  const response = { status, data, config, headers: {}, statusText: '' }
  if (status < 400) return Promise.resolve(response)
  return Promise.reject(new AxiosError('failed', 'ERR_BAD_REQUEST', config, null, response))
}
const fail = (config, status, code) => reply(config, status, { error: { code, message: `${code}.` } })
const offline = (config) => Promise.reject(new AxiosError('Network Error', 'ERR_NETWORK', config))
const deferred = () => {
  let resolve
  const promise = new Promise((r) => { resolve = r })
  return { promise, resolve }
}
const press = async (name) => { await fireEvent.press(screen.getByRole('button', { name })) }
const tick = (ms = 0) => act(() => new Promise((resolve) => setTimeout(resolve, ms)))

beforeEach(async () => {
  jest.clearAllMocks()
  calls = []
  setSessionEndedHandler(ended)
  onRefresh = (config) => reply(config, 200, renewed)
  onRequest = (config) => reply(config, 200, {})
  axios.defaults.adapter = (config) => onRefresh(config)
  api.defaults.adapter = (config) => {
    calls.push(`${config.method} ${config.url}`)
    return onRequest(config)
  }
  await saveSession({ access_token: 'old', refresh_token: 'r1' })
})
afterAll(() => {
  axios.defaults.adapter = realAdapter.axios
  api.defaults.adapter = realAdapter.api
})

// First in this file: /meta/options is cached after its first success.
test('M33 and L53: a failed options request is repeated, and an old build is offered the download', async () => {
  jest.useFakeTimers()
  await clearSession()
  let tries = 0
  onRequest = (config) => {
    tries += 1
    return tries === 1 ? offline(config) : reply(config, 200, { categories: [], cities: [], work_modes: [], min_android_build: 99, android_download_url: 'https://example.com/app.apk' })
  }
  const open = jest.spyOn(Linking, 'openURL').mockResolvedValue()
  await render(<RootLayout />)
  await act(() => jest.advanceTimersByTimeAsync(11000))
  await press('Download the update')
  expect(open).toHaveBeenCalledWith('https://example.com/app.apk')
  jest.useRealTimers()
})

describe('session', () => {
  test('H17: logging out while the session is being renewed stays logged out', async () => {
    const answer = deferred()
    onRefresh = (config) => answer.promise.then(() => reply(config, 200, renewed))
    const renewal = renewSession()
    await tick()
    await clearSession()
    answer.resolve()
    await expect(renewal).rejects.toMatchObject({ code: 'CANCELED' })
    expect(getAccessToken()).toBeNull()
    expect(await getRefreshToken()).toBeNull()
  })

  test('H17: a late refusal for the old session leaves the next login alone', async () => {
    const answer = deferred()
    onRefresh = (config) => answer.promise.then(() => fail(config, 401, 'UNAUTHENTICATED'))
    onRequest = (config) => fail(config, 401, 'UNAUTHENTICATED')
    const request = api.get('/x').catch((e) => e)
    await tick()
    await clearSession()
    await saveSession({ access_token: 'other', refresh_token: 'other-refresh' })
    answer.resolve()
    await request
    expect(await getRefreshToken()).toBe('other-refresh')
    expect(ended).not.toHaveBeenCalled()
  })

  test('M31: a lost renewal answer is asked for again inside the server’s 60 s grace', async () => {
    const timeouts = []
    onRefresh = (config) => {
      timeouts.push(config.timeout)
      return timeouts.length === 1 ? offline(config) : reply(config, 200, renewed)
    }
    await renewSession()
    expect(timeouts).toEqual([REFRESH_TIMEOUT, REFRESH_TIMEOUT])
    expect(REFRESH_TIMEOUT).toBeLessThan(60000)
    expect(await getRefreshToken()).toBe('r2')
  })

  test('M28: a deactivated account is signed out', async () => {
    onRequest = (config) => fail(config, 403, 'ACCOUNT_DEACTIVATED')
    await expect(api.get('/x')).rejects.toMatchObject({ code: 'ACCOUNT_DEACTIVATED' })
    expect(await getRefreshToken()).toBeNull()
    expect(ended).toHaveBeenCalledTimes(1)
  })

  test('L58: an unreadable or undeletable store does not trap the app', async () => {
    SecureStore.getItemAsync.mockRejectedValueOnce(new Error('cannot decrypt'))
    expect(await getRefreshToken()).toBeNull()
    SecureStore.deleteItemAsync.mockRejectedValueOnce(new Error('cannot delete'))
    await expect(clearSession()).resolves.toBeUndefined()
  })

  test('M32: ending a session clears the picked resume files', async () => {
    const remove = jest.fn()
    Directory.mockImplementationOnce(function () { Object.assign(this, { exists: true, delete: remove }) })
    await clearSession()
    expect(Directory).toHaveBeenCalledWith('file:///cache', 'DocumentPicker')
    expect(remove).toHaveBeenCalled()
  })
})

test('M32: the picked copy is deleted after an upload, even a refused one', async () => {
  const profile = { skills: [], resume: null }
  onRequest = (config) => (config.method === 'get' ? reply(config, 200, profile) : fail(config, 422, 'UNREADABLE'))
  DocumentPicker.getDocumentAsync.mockResolvedValue({ assets: [{ uri: 'file:///cache/DocumentPicker/cv.pdf', name: 'cv.pdf', size: 100 }] })
  await render(<Resume />)
  await screen.findByText('No resume uploaded.')
  await press('Upload resume')
  expect(await screen.findByText(/UNREADABLE/)).toBeTruthy()
  expect(File).toHaveBeenCalledWith('file:///cache/DocumentPicker/cv.pdf')
  expect(File.mock.instances[0].delete).toHaveBeenCalled()
})

test('M29: Load more is not offered for the old list when a filter change fails', async () => {
  const listing = (id) => ({ id, title: `Role ${id}`, company: { name: 'Acme' }, category: { name: 'Data' }, required_skills: [], source: 'recruiter', eligibility: { eligible: true, reasons: [] } })
  onRequest = (config) => (config.params.q
    ? offline(config)
    : reply(config, 200, { items: [listing(1)], total: 30, page: 1, size: 10 }))
  await render(<Search />)
  await screen.findByRole('button', { name: 'Load more' })
  await fireEvent.changeText(screen.getByLabelText('Search title, description or company'), 'data')
  await tick(500)
  expect(await screen.findByText(/Cannot reach the server/)).toBeTruthy()
  expect(screen.getByText('Role 1')).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Load more' })).toBeNull()
})

test('L57: a typed stipend applies without leaving the field', async () => {
  const sent = []
  onRequest = (config) => {
    if (config.url === '/internships') sent.push(config.params)
    return reply(config, 200, config.url === '/meta/options' ? { categories: [], cities: [], work_modes: [] } : { items: [], total: 0 })
  }
  await render(<Search />)
  await screen.findByText('0 results')
  await press('Filters, 0 active')
  await fireEvent.changeText(screen.getByLabelText('Stipend at least (₹)'), '5000')
  await tick(800)
  expect(sent.at(-1)).toMatchObject({ min_stipend: '5000' })
})

describe('internship links', () => {
  test.each(['../../students/me', '7/skill-gap', '7?x=1', '0', 'abc'])('M30: the id %s reaches no endpoint', async (id) => {
    mockParams = { id }
    await render(<InternshipDetail />)
    expect(await screen.findByText('Internship not found')).toBeTruthy()
    expect(calls).toEqual([])
  })

  test('L55: a link from outside cannot name its source', () => {
    expect(redirectSystemPath({ path: 'interntern://internship/7?source=recommendation' })).toBe('interntern://internship/7')
    expect(redirectSystemPath({ path: '/internship/7#source=recommendation' })).toBe('/internship/7')
  })

  test('L54: after a refusal Apply stays off while the details cannot be reloaded', async () => {
    mockParams = { id: '7' }
    const detail = { id: 7, title: 'Data Intern', company: { name: 'Acme' }, category: { name: 'Data' }, source: 'recruiter', work_mode: 'remote',
      description: '', eligible_degrees: [], eligible_branches: [], eligible_years: [], eligibility: { eligible: true, reasons: [] }, applied: false, openings: 1 }
    const gap = { matched_required: [], missing_required: [], matched_preferred: [], missing_preferred: [] }
    let refused = false
    onRequest = (config) => {
      if (config.method === 'post') {
        refused = true
        return fail(config, 409, 'INTERNSHIP_CLOSED')
      }
      if (refused) return offline(config)
      return reply(config, 200, config.url.endsWith('skill-gap') ? gap : detail)
    }
    await render(<InternshipDetail />)
    await screen.findByText('Data Intern')
    await press('Apply')
    await press('Send application')
    await tick()
    expect(screen.getByRole('button', { name: 'Apply' })).toBeDisabled()
    expect(calls.filter((c) => c === 'get /internships/7')).toHaveLength(2)
  })
})

test('L52: when only the log-in after registering fails, the button logs in instead of registering again', async () => {
  await clearSession()
  let logins = 0
  onRequest = (config) => {
    if (config.url === '/auth/register') return reply(config, 201, {})
    logins += 1
    return offline(config)
  }
  await render(<AuthProvider><Register /></AuthProvider>)
  await fireEvent.changeText(screen.getByLabelText('Full name'), 'Asha Rao')
  await fireEvent.changeText(screen.getByLabelText('Email'), 'asha@example.com')
  await fireEvent.changeText(screen.getByLabelText('Password'), 'long enough')
  await press('Create account')
  expect(await screen.findByText(/Your account was created/)).toBeTruthy()
  await press('Log in')
  expect(logins).toBe(2)
  expect(calls.filter((c) => c === 'post /auth/register')).toHaveLength(1)
})
