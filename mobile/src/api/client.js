/**
 * The one Axios instance. It adds the bearer token, turns every failure into { status, code, message, details },
 * and renews an expired session once before giving up.
 */
import axios from 'axios'

import { API_BASE_URL } from '../config'
import { clearSession, getAccessToken, getGeneration, getRefreshToken, saveSession } from './session'

// The free server sleeps when idle and needs about a minute to wake, so the limit is longer than on the website.
const TIMEOUT = 90000
// The server accepts a used refresh token again for 60 seconds only, in case its answer was lost. A renewal
// therefore gives up sooner than that and asks once more; the two tries together last as long as TIMEOUT.
export const REFRESH_TIMEOUT = TIMEOUT / 2
const api = axios.create({ baseURL: API_BASE_URL, timeout: TIMEOUT })

let sessionEndedHandler = () => {}
/** AuthContext registers what to do when the session cannot be renewed. */
export function setSessionEndedHandler(handler) {
  sessionEndedHandler = handler
}

/** Map an Axios error to the API's error shape ({"error": {code, message, details}}, design §6.2). */
export function toApiError(error) {
  if (error?.code === 'ERR_CANCELED') return { status: 0, code: 'CANCELED', message: 'Request cancelled.', details: null }
  const response = error?.response
  if (!response) {
    return { status: 0, code: 'NETWORK_ERROR', message: 'Cannot reach the server. Check your connection and try again.', details: null }
  }
  const body = response.data?.error
  return {
    status: response.status,
    code: body?.code || 'HTTP_ERROR',
    message: body?.message || 'Something went wrong. Please try again.',
    details: body?.details ?? null,
  }
}

async function requestRefresh(token) {
  const send = () => axios.post(`${API_BASE_URL}/auth/refresh`, { refresh_token: token }, { timeout: REFRESH_TIMEOUT })
  try {
    return (await send()).data
  } catch (error) {
    if (error.response) throw error // the server answered, so asking again would not help
    return (await send()).data
  }
}

const loggedOut = () => ({ status: 0, code: 'CANCELED', message: 'You have logged out.', details: null })

let renewing = null
/**
 * Exchange the refresh token for a new session. Calls made at the same time share one request, because a refresh
 * token works once. Without a connection the stored token is kept, so the user stays logged in.
 */
export function renewSession() {
  renewing ??= (async () => {
    const started = getGeneration() // if this changes, the user logged out while we were waiting
    const token = await getRefreshToken()
    if (!token) throw { status: 401, code: 'UNAUTHENTICATED', message: 'Please log in.', details: null }
    let data
    try {
      data = await requestRefresh(token)
    } catch (error) {
      if (started !== getGeneration()) throw loggedOut()
      const apiError = toApiError(error)
      if (apiError.status === 401 || apiError.status === 403) await clearSession()
      throw apiError
    }
    if (started !== getGeneration()) throw loggedOut() // do not bring the ended session back
    await saveSession(data)
    return data
  })().finally(() => {
    renewing = null
  })
  return renewing
}

api.interceptors.request.use((config) => {
  const token = getAccessToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  config.session ??= getGeneration() // a repeated request keeps the session it was first sent in
  return config
})

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const apiError = toApiError(error)
    const { config } = error
    // An answer to a request from a session that has ended changes nothing.
    if (config && config.session !== getGeneration()) return Promise.reject(apiError)
    if (apiError.code === 'ACCOUNT_DEACTIVATED' && config?.headers.Authorization) {
      await clearSession()
      sessionEndedHandler()
      return Promise.reject(apiError)
    }
    // A wrong password (login, delete account) is also a 401, but the session is still valid.
    const expired = apiError.status === 401 && apiError.code !== 'INVALID_CREDENTIALS'
    if (!expired || !config || config.retried) return Promise.reject(apiError)
    try {
      // Another request may have renewed the session while this one was on its way.
      const current = getAccessToken()
      if (!current || config.headers.Authorization === `Bearer ${current}`) await renewSession()
    } catch (renewError) {
      if (renewError.status === 401 || renewError.status === 403) sessionEndedHandler()
      return Promise.reject(renewError)
    }
    return api({ ...config, retried: true })
  },
)

export default api
