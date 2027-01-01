/**
 * Route guard (design §8.1): no user → /login (then back here); wrong role → the user's own home.
 * After a chosen logout nothing is remembered, so the next person does not land on this page or search.
 * If the session could not be checked (server error, no network), offer a retry instead of the login page.
 * A convenience only: the server enforces every permission (NFR-06).
 */
import { Navigate, Outlet, useLocation } from 'react-router'

import ErrorState from '../components/ErrorState.jsx'
import LoadingState from '../components/LoadingState.jsx'
import { homeFor, useAuth } from '../hooks/useAuth.js'

export default function ProtectedRoute({ roles }) {
  const { user, checking, sessionError, retrySession, loggedOut, expiredUserId } = useAuth()
  const location = useLocation()
  if (checking) return <LoadingState label="Checking your session…" heading className="container-page py-12" />
  if (!user && sessionError) {
    return (
      <div className="container-page py-12">
        <ErrorState title="Couldn't check your session" error={sessionError} onRetry={retrySession} />
      </div>
    )
  }
  if (!user) {
    const back = loggedOut ? null : { from: location.pathname + location.search, userId: expiredUserId }
    return <Navigate to="/login" replace state={back} />
  }
  if (roles && !roles.includes(user.role)) return <Navigate to={homeFor(user.role)} replace />
  return <Outlet />
}
