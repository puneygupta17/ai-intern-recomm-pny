/**
 * The one Axios instance (design §9.7): base URL from VITE_API_BASE_URL, sends the login cookie,
 * turns every failure into { status, code, message, details }, and reports a 401 so the app can log out.
 */
import axios from 'axios'

/**
 * The login token is in an HttpOnly cookie, which scripts cannot read (design §9.1). This key only records that
 * there is a session, with a new value for each login, so that every tab notices a login, logout or switch.
 */
export const SESSION_KEY = 'irs.session'
/** The user logged out, but the server has not yet confirmed that the cookie is gone. */
export const LOGOUT_PENDING = 'logout-pending'

export function hasSession() {
  const session = localStorage.getItem(SESSION_KEY)
  return Boolean(session) && session !== LOGOUT_PENDING
}

localStorage.removeItem('irs.token') // earlier versions kept the token itself here

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1',
  timeout: 30000,
  withCredentials: true, // in development the API is on another port
  headers: { 'X-Client': 'web' }, // without it the server ignores the cookie (protection against CSRF)
})

api.interceptors.request.use((config) => {
  config.session = localStorage.getItem(SESSION_KEY)
  return config
})

let unauthorizedHandler = () => {}

/** True when the server says this session is over: an expired or revoked token, or a deactivated account. */
export function endsSession(error) {
  if (error.code === 'ACCOUNT_DEACTIVATED') return true
  // A wrong password (login, delete account) is also a 401, but the session is still valid.
  return error.status === 401 && error.code !== 'INVALID_CREDENTIALS'
}

/** AuthContext registers what to do when the server says the session is no longer valid. */
export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = handler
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

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const apiError = toApiError(error)
    // A late answer to a request made in an earlier session says nothing about the current session.
    const current = !error?.config || error.config.session === localStorage.getItem(SESSION_KEY)
    if (current && endsSession(apiError)) unauthorizedHandler(apiError)
    return Promise.reject(apiError)
  },
)

/** Download a file from an authorised endpoint (it needs the X-Client header, so a plain link won't do). */
export async function downloadFile(path, filename) {
  const response = await api.get(path, { responseType: 'blob' })
  const url = URL.createObjectURL(response.data)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

export default api
