/** Session renewal: axios adapters stand in for the server, so the real interceptors run. */
import axios, { AxiosError } from 'axios'

import api, { renewSession, setSessionEndedHandler } from '../api/client'
import { clearSession, getAccessToken, getRefreshToken, saveSession } from '../api/session'

const renewed = { access_token: 'new', refresh_token: 'r2', user: { id: 1, role: 'student' } }
let refreshCalls
let onRefresh // answers POST /auth/refresh
let onRequest // answers every other request
const ended = jest.fn()

const reply = (config, status, data) => {
  const response = { status, data, config, headers: {}, statusText: '' }
  if (status < 400) return Promise.resolve(response)
  return Promise.reject(new AxiosError('failed', 'ERR_BAD_REQUEST', config, null, response))
}
const refused = (config, code = 'UNAUTHENTICATED') => reply(config, 401, { error: { code, message: 'No.' } })
const offline = (config) => Promise.reject(new AxiosError('Network Error', 'ERR_NETWORK', config))

beforeEach(async () => {
  refreshCalls = 0
  ended.mockClear()
  setSessionEndedHandler(ended)
  onRefresh = (config) => reply(config, 200, renewed)
  onRequest = (config) => (config.headers.Authorization === 'Bearer new' ? reply(config, 200, 'data') : refused(config))
  axios.defaults.adapter = (config) => {
    refreshCalls += 1
    return onRefresh(config)
  }
  api.defaults.adapter = (config) => onRequest(config)
  await saveSession({ access_token: 'old', refresh_token: 'r1' })
})

test('an expired access token is renewed and the request is repeated', async () => {
  expect((await api.get('/x')).data).toBe('data')
  expect(getAccessToken()).toBe('new')
  expect(await getRefreshToken()).toBe('r2')
})

test('requests that expire together share one renewal', async () => {
  await Promise.all([api.get('/a'), api.get('/b'), api.get('/c')])
  expect(refreshCalls).toBe(1)
})

test('a request is repeated only once', async () => {
  let calls = 0
  onRequest = (config) => {
    calls += 1
    return refused(config)
  }
  await expect(api.get('/x')).rejects.toMatchObject({ status: 401 })
  expect(calls).toBe(2)
})

test('a wrong password does not renew the session', async () => {
  onRequest = (config) => refused(config, 'INVALID_CREDENTIALS')
  await expect(api.post('/students/me/delete-account')).rejects.toMatchObject({ code: 'INVALID_CREDENTIALS' })
  expect(refreshCalls).toBe(0)
})

test('without a connection the stored token is kept', async () => {
  onRefresh = offline
  await expect(api.get('/x')).rejects.toMatchObject({ code: 'NETWORK_ERROR' })
  expect(await getRefreshToken()).toBe('r1')
  expect(ended).not.toHaveBeenCalled()
})

test('a refused renewal ends the session', async () => {
  onRefresh = (config) => refused(config)
  await expect(api.get('/x')).rejects.toMatchObject({ status: 401 })
  expect(await getRefreshToken()).toBeNull()
  expect(ended).toHaveBeenCalledTimes(1)
})

test('with no stored token nothing is sent', async () => {
  await clearSession()
  await expect(renewSession()).rejects.toMatchObject({ status: 401 })
  expect(refreshCalls).toBe(0)
})
