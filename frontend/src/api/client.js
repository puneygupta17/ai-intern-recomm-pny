/**
 * The one Axios instance (design §9.7): base URL from VITE_API_BASE_URL, adds the bearer token,
 * turns every failure into { status, code, message, details }, and reports a 401 so the app can log out.
 */
import axios from 'axios'

export const TOKEN_KEY = 'irs.token'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1',
  timeout: 30000,
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) config.headers.Authorization = `Bearer ${token}`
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
    // A late answer to a request made with an earlier token says nothing about the current session.
    const sent = error?.config?.headers?.Authorization
    const current = !sent || sent === `Bearer ${localStorage.getItem(TOKEN_KEY)}`
    if (current && endsSession(apiError)) unauthorizedHandler(apiError)
    return Promise.reject(apiError)
  },
)

/** Download a file from an authorised endpoint (the token must be sent, so a plain link won't do). */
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
