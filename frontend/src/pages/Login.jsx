/** Wireframe §8.3. The error message is the server's generic one (FR-S-02). */
import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'

import Alert from '../components/Alert.jsx'
import PasswordInput from '../components/PasswordInput.jsx'
import { homeFor, useAuth } from '../hooks/useAuth.js'

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  async function onSubmit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const user = await login(email, password)
      navigate(location.state?.from || homeFor(user.role), { replace: true })
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto max-w-md px-4 py-14 sm:py-20">
      <h1 className="page-title text-center">Welcome back</h1>
      <p className="mb-8 mt-2 text-center text-sm text-slate-600">Log in to see your matches and applications.</p>
      <form className="card space-y-4 shadow-lift" onSubmit={onSubmit} noValidate>
        <div>
          <label htmlFor="email" className="label">Email</label>
          <input id="email" type="email" className="input" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </div>
        <div>
          <div className="flex items-baseline justify-between">
            <label htmlFor="password" className="label">Password</label>
            <Link to="/forgot-password" className="tap-area mb-1.5 text-sm font-medium text-indigo-700 hover:underline">Forgot password?</Link>
          </div>
          <PasswordInput id="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </div>
        <Alert kind="error">{error?.message}</Alert>
        <button type="submit" className="btn-primary w-full" disabled={busy || !email || !password}>
          {busy ? 'Logging in…' : 'Log in'}
        </button>
        <p className="text-center text-sm text-slate-600">
          No account? <Link to="/register" className="tap-area font-medium text-indigo-700 hover:underline">Sign up</Link>
        </p>
      </form>
    </div>
  )
}
