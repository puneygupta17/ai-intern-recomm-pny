import { useContext } from 'react'

import { AuthContext } from '../context/authContext.js'

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside <AuthProvider>')
  return context
}

/** Each role's home page; used after login and when a route is opened by the wrong role. */
export function homeFor(role) {
  return { student: '/student', recruiter: '/recruiter', admin: '/admin' }[role] || '/'
}
