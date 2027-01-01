/**
 * Auth state for the whole app (design §9.7): the current user, plus login, register and logout.
 * The login token is in an HttpOnly cookie that only the server can set or remove (design §9.1).
 *
 * The cookie is shared by every tab, so each tab follows it (`storage` event): it must never show one account
 * while saving into another. A session ends only when the server says so (401, or a deactivated account);
 * any other failure keeps the session and offers a retry.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

import api, { endsSession, hasSession, LOGOUT_PENDING, SESSION_KEY, setUnauthorizedHandler } from '../api/client.js'
import { AuthContext } from './authContext.js'

// `loggedOut`: the user chose to leave. `expiredUserId`: whose session the server ended (only they are sent back).
const SIGNED_OUT = { user: null, checking: false, sessionError: null, loggedOut: false, expiredUserId: null, notice: null }

export function AuthProvider({ children }) {
  // While an earlier session is being checked we don't know yet whether someone is logged in.
  const [state, setState] = useState(() => ({ ...SIGNED_OUT, checking: hasSession() }))
  // Counts session changes, so a late answer about an earlier session is ignored.
  const session = useRef(0)

  const signedIn = useCallback((user) => setState({ ...SIGNED_OUT, user }), [])

  // The logout request in progress, if any. A new login waits for it: its late answer would remove the new cookie.
  const ending = useRef(null)
  const removeCookie = useCallback(() => {
    async function send() {
      try {
        await api.post('/auth/logout')
        if (localStorage.getItem(SESSION_KEY) === LOGOUT_PENDING) localStorage.removeItem(SESSION_KEY)
      } catch {
        // No connection: the note stays, and the next visit asks again. The cookie also expires by itself.
      }
    }
    ending.current = send()
  }, [])

  const logout = useCallback(() => {
    session.current += 1
    localStorage.setItem(SESSION_KEY, LOGOUT_PENDING)
    setState({ ...SIGNED_OUT, loggedOut: true })
    removeCookie()
  }, [removeCookie])

  /** The server (or another tab) ended the session. */
  const expire = useCallback((error) => {
    session.current += 1
    if (hasSession()) localStorage.removeItem(SESSION_KEY) // another tab's unconfirmed logout is kept
    const notice = error?.code === 'ACCOUNT_DEACTIVATED' ? error.message : null
    setState((s) => (s.user
      ? { ...SIGNED_OUT, expiredUserId: s.user.id, notice }
      : { ...s, checking: false, sessionError: null, notice: notice ?? s.notice }))
  }, [])

  const loadUser = useCallback(() => {
    session.current += 1
    const asked = session.current
    return api.get('/auth/me').then(
      (response) => {
        if (session.current === asked) signedIn(response.data)
      },
      (error) => {
        if (session.current !== asked) return
        if (endsSession(error)) expire(error)
        else setState((s) => ({ ...s, checking: false, sessionError: error }))
      },
    )
  }, [signedIn, expire])

  const retrySession = useCallback(() => {
    setState((s) => ({ ...s, checking: true, sessionError: null }))
    loadUser()
  }, [loadUser])

  useEffect(() => {
    setUnauthorizedHandler(expire)
  }, [expire])

  useEffect(() => {
    if (hasSession()) loadUser()
    else if (localStorage.getItem(SESSION_KEY) === LOGOUT_PENDING) removeCookie()
  }, [loadUser, removeCookie])

  // Another tab logged in or out. `key` is null when all of localStorage was cleared.
  useEffect(() => {
    function onStorage(event) {
      if (event.key !== SESSION_KEY && event.key !== null) return
      if (!hasSession()) {
        expire()
        return
      }
      // Unmount the signed-in pages at once: their forms belong to the previous session.
      setState((s) => ({ ...SIGNED_OUT, checking: true, expiredUserId: s.user?.id ?? s.expiredUserId }))
      loadUser()
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [expire, loadUser])

  const login = useCallback(async (email, password) => {
    await ending.current
    const { data } = await api.post('/auth/login', { email, password })
    session.current += 1
    localStorage.setItem(SESSION_KEY, `${Date.now()}-${Math.random()}`)
    signedIn(data.user)
    return data.user
  }, [signedIn])

  /** An error with `registered: true` means the account exists and only the login after it failed. */
  const register = useCallback(async (payload) => {
    await api.post('/auth/register', payload)
    try {
      return await login(payload.email, payload.password)
    } catch (error) {
      throw { ...error, registered: true }
    }
  }, [login])

  const refreshUser = useCallback(async () => {
    const asked = session.current
    const { data } = await api.get('/auth/me')
    if (session.current === asked) setState((s) => ({ ...s, user: data }))
    return data
  }, [])

  const value = useMemo(
    () => ({ ...state, login, register, logout, refreshUser, retrySession }),
    [state, login, register, logout, refreshUser, retrySession],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
