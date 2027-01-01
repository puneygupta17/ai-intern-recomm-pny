/**
 * Auth state for the whole app (design §9.7): the current user, plus login, register and logout.
 * The JWT is kept in localStorage (trade-off documented in design §9.1 / D14). Logout is client-side.
 *
 * The token is shared by every tab, so each tab follows it (`storage` event): it must never show one account
 * while saving into another. A session ends only when the server says so (401, or a deactivated account);
 * any other failure keeps the token and offers a retry.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

import api, { endsSession, setUnauthorizedHandler, TOKEN_KEY } from '../api/client.js'
import { AuthContext } from './authContext.js'

// `loggedOut`: the user chose to leave. `expiredUserId`: whose session the server ended (only they are sent back).
const SIGNED_OUT = { user: null, checking: false, sessionError: null, loggedOut: false, expiredUserId: null, notice: null }

export function AuthProvider({ children }) {
  // While a stored token is being checked we don't know yet whether someone is logged in.
  const [state, setState] = useState(() => ({ ...SIGNED_OUT, checking: Boolean(localStorage.getItem(TOKEN_KEY)) }))
  // Counts session changes, so a late answer about an earlier session is ignored.
  const session = useRef(0)

  const signedIn = useCallback((user) => setState({ ...SIGNED_OUT, user }), [])

  const logout = useCallback(() => {
    session.current += 1
    localStorage.removeItem(TOKEN_KEY)
    setState({ ...SIGNED_OUT, loggedOut: true })
  }, [])

  /** The server (or another tab) ended the session. */
  const expire = useCallback((error) => {
    session.current += 1
    localStorage.removeItem(TOKEN_KEY)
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
    if (localStorage.getItem(TOKEN_KEY)) loadUser()
  }, [loadUser])

  // Another tab logged in or out. `key` is null when all of localStorage was cleared.
  useEffect(() => {
    function onStorage(event) {
      if (event.key !== TOKEN_KEY && event.key !== null) return
      if (!localStorage.getItem(TOKEN_KEY)) {
        expire()
        return
      }
      // Unmount the signed-in pages at once: their forms belong to the previous token.
      setState((s) => ({ ...SIGNED_OUT, checking: true, expiredUserId: s.user?.id ?? s.expiredUserId }))
      loadUser()
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [expire, loadUser])

  const login = useCallback(async (email, password) => {
    const { data } = await api.post('/auth/login', { email, password })
    session.current += 1
    localStorage.setItem(TOKEN_KEY, data.access_token)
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
