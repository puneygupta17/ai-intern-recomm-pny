/**
 * Route guard (design §8.1): no user → /login (then back here); wrong role → the user's own home.
 * A convenience only: the server enforces every permission (NFR-06).
 */
import { Navigate, Outlet, useLocation } from 'react-router'

import LoadingState from '../components/LoadingState.jsx'
import { homeFor, useAuth } from '../hooks/useAuth.js'

export default function ProtectedRoute({ roles }) {
  const { user, checking } = useAuth()
  const location = useLocation()
  if (checking) return <LoadingState label="Checking your session…" heading className="container-page py-12" />
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />
  if (roles && !roles.includes(user.role)) return <Navigate to={homeFor(user.role)} replace />
  return <Outlet />
}
