/** Who is logged in. status: 'checking' | 'offline' (start-up could not reach the server) | 'ready'. */
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'

import api, { renewSession, setSessionEndedHandler } from '../api/client'
import { clearSession, getRefreshToken, saveSession } from '../api/session'

const AuthContext = createContext(null)
export const useAuth = () => useContext(AuthContext)

export const NOT_STUDENT = 'This app is for students. Recruiters and admins, please use the website.'

async function endOnServer(token) {
  if (token) await api.post('/auth/logout', { refresh_token: token }).catch(() => {}) // best effort: it also expires by itself
}

/** Ask the server who the stored session belongs to. Returns the next { user, status }. */
async function restoreSession() {
  try {
    const user = (await getRefreshToken()) ? (await renewSession()).user : null
    return { user, status: 'ready' }
  } catch (error) {
    return { user: null, status: error.status === 401 || error.status === 403 ? 'ready' : 'offline' }
  }
}

export function AuthProvider({ children }) {
  const [{ user, status }, setState] = useState({ user: null, status: 'checking' })
  const setUser = useCallback((next) => setState((s) => ({ ...s, user: next })), [])

  useEffect(() => {
    setSessionEndedHandler(() => setUser(null))
    restoreSession().then(setState)
  }, [setUser])

  const restore = useCallback(async () => {
    setState({ user: null, status: 'checking' })
    setState(await restoreSession())
  }, [])

  const login = useCallback(async (email, password) => {
    const { data } = await api.post('/auth/login', { email, password, remember: true })
    if (data.user.role !== 'student') {
      await endOnServer(data.refresh_token)
      throw { status: 403, code: 'NOT_STUDENT', message: NOT_STUDENT, details: null }
    }
    await saveSession(data)
    setUser(data.user)
  }, [setUser])

  const register = useCallback(async (form) => {
    await api.post('/auth/register', { ...form, role: 'student' })
    try {
      await login(form.email, form.password)
    } catch {
      // The account exists now, so registering again would be refused.
      throw { status: 0, code: 'REGISTERED', message: 'Your account was created, but we could not log you in. Tap Log in to try again.', details: null }
    }
  }, [login])

  /** `onServer: false` after the account was deleted: its sessions are already gone. */
  const logout = useCallback(async ({ onServer = true } = {}) => {
    const token = await getRefreshToken()
    await clearSession()
    setUser(null)
    if (onServer) endOnServer(token)
  }, [setUser])

  const value = useMemo(() => ({ user, status, restore, login, register, logout }), [user, status, restore, login, register, logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
