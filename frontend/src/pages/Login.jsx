/** Wireframe §8.3. The error message is the server's generic one (FR-S-02). */
import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'

import Alert from '../components/Alert.jsx'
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
    <div className="mx-auto max-w-sm">
      <h1 className="page-title mb-6">Log in</h1>
      <form className="card space-y-4" onSubmit={onSubmit} noValidate>
        <div>
          <label htmlFor="email" className="label">Email</label>
          <input id="email" type="email" className="input" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </div>
        <div>
          <label htmlFor="password" className="label">Password</label>
          <input id="password" type="password" className="input" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </div>
        <Alert kind="error">{error?.message}</Alert>
        <button type="submit" className="btn-primary w-full" disabled={busy || !email || !password}>
          {busy ? 'Logging in…' : 'Log in'}
        </button>
        <p className="text-center text-sm text-slate-600">
          No account? <Link to="/register" className="font-medium text-indigo-700 hover:underline">Sign up</Link>
        </p>
      </form>
    </div>
  )
}
