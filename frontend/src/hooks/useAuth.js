import { useContext } from 'react'

import { AuthContext } from '../context/authContext.js'

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside <AuthProvider>')
  return context
}

/**
 * Where to go after logging in: back to the page ProtectedRoute sent the visitor from, unless that page
 * belonged to a different account whose session ran out.
 */
export function returnPath(state, user) {
  const mine = !state?.userId || state.userId === user.id
  return (mine && state?.from) || homeFor(user.role)
}

/** Each role's home page; used after login and when a route is opened by the wrong role. */
export function homeFor(role) {
  return { student: '/student', recruiter: '/recruiter', admin: '/admin' }[role] || '/'
}
