/**
 * Auth state for the whole app (design §9.7): the current user, plus login, register and logout.
 * The JWT is kept in localStorage (trade-off documented in design §9.1 / D14). Logout is client-side.
 */
import { useCallback, useEffect, useMemo, useState } from 'react'

import api, { setUnauthorizedHandler, TOKEN_KEY } from '../api/client.js'
import { AuthContext } from './authContext.js'

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  // While a stored token is being checked we don't know yet whether someone is logged in.
  const [checking, setChecking] = useState(() => Boolean(localStorage.getItem(TOKEN_KEY)))

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY)
    setUser(null)
  }, [])

  useEffect(() => {
    setUnauthorizedHandler(logout)
  }, [logout])

  useEffect(() => {
    if (!localStorage.getItem(TOKEN_KEY)) return
    let active = true
    api.get('/auth/me')
      .then((response) => active && setUser(response.data))
      .catch(() => active && logout())
      .finally(() => active && setChecking(false))
    return () => {
      active = false
    }
  }, [logout])

  const login = useCallback(async (email, password) => {
    const { data } = await api.post('/auth/login', { email, password })
    localStorage.setItem(TOKEN_KEY, data.access_token)
    setUser(data.user)
    return data.user
  }, [])

  const register = useCallback(async (payload) => {
    await api.post('/auth/register', payload)
    return login(payload.email, payload.password)
  }, [login])

  const refreshUser = useCallback(async () => {
    const { data } = await api.get('/auth/me')
    setUser(data)
    return data
  }, [])

  const value = useMemo(
    () => ({ user, checking, login, register, logout, refreshUser }),
    [user, checking, login, register, logout, refreshUser],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
