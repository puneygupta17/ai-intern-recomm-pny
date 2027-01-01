/** The Axios client: login cookie, error mapping (design §6.2) and the 401 logout hook. */
import { afterEach, describe, expect, it, vi } from 'vitest'

import api, { setUnauthorizedHandler, toApiError, SESSION_KEY } from '../api/client.js'

const respondWith = (status, data) => (config) =>
  status < 400
    ? Promise.resolve({ status, data, headers: {}, config, statusText: 'OK' })
    : Promise.reject(Object.assign(new Error(`HTTP ${status}`), { config, response: { status, data } }))

afterEach(() => {
  delete api.defaults.adapter
  setUnauthorizedHandler(() => {})
})

describe('toApiError', () => {
  it('reads the API error envelope', () => {
    const err = { response: { status: 409, data: { error: { code: 'ALREADY_APPLIED', message: 'You have already applied.', details: null } } } }
    expect(toApiError(err)).toEqual({ status: 409, code: 'ALREADY_APPLIED', message: 'You have already applied.', details: null })
  })

  it('keeps field details for validation errors', () => {
    const details = [{ field: 'cgpa', issue: 'must be ≤ 10' }]
    const err = { response: { status: 422, data: { error: { code: 'VALIDATION_ERROR', message: 'Invalid input.', details } } } }
    expect(toApiError(err).details).toBe(details)
  })

  it('handles a network failure, a non-JSON error and a cancelled request', () => {
    expect(toApiError({ message: 'Network Error' })).toMatchObject({ status: 0, code: 'NETWORK_ERROR' })
    expect(toApiError({ response: { status: 502, data: '<html>' } })).toMatchObject({ status: 502, code: 'HTTP_ERROR' })
    expect(toApiError({ code: 'ERR_CANCELED' })).toMatchObject({ code: 'CANCELED' })
  })
})

describe('interceptors', () => {
  it('sends the login cookie with the header the server requires, and no token of its own', async () => {
    localStorage.setItem(SESSION_KEY, 'some-session')
    let seen
    api.defaults.adapter = (config) => {
      seen = config
      return respondWith(200, {})(config)
    }
    await api.get('/auth/me')
    expect(seen.withCredentials).toBe(true)
    expect(seen.headers['X-Client']).toBe('web')
    expect(seen.headers.Authorization).toBeUndefined()
  })

  it('rejects with the mapped error and reports a 401 so the app logs out', async () => {
    const onUnauthorized = vi.fn()
    setUnauthorizedHandler(onUnauthorized)
    api.defaults.adapter = respondWith(401, { error: { code: 'UNAUTHENTICATED', message: 'Please log in.', details: null } })
    await expect(api.get('/students/me/profile')).rejects.toMatchObject({ status: 401, code: 'UNAUTHENTICATED' })
    expect(onUnauthorized).toHaveBeenCalledOnce()
  })

  it('does not log out on a failed login (also a 401)', async () => {
    const onUnauthorized = vi.fn()
    setUnauthorizedHandler(onUnauthorized)
    api.defaults.adapter = respondWith(401, { error: { code: 'INVALID_CREDENTIALS', message: 'Invalid email or password.', details: null } })
    await expect(api.post('/auth/login', {})).rejects.toMatchObject({ code: 'INVALID_CREDENTIALS' })
    expect(onUnauthorized).not.toHaveBeenCalled()
  })
})
