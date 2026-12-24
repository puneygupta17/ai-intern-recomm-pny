/** Ask for a password reset link. The answer is the same whether or not the email has an account. */
import { useState } from 'react'
import { Link } from 'react-router'

import api from '../api/client.js'
import Alert from '../components/Alert.jsx'

export default function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [error, setError] = useState(null)
  const [sentMessage, setSentMessage] = useState(null)
  const [busy, setBusy] = useState(false)

  async function onSubmit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const { data } = await api.post('/auth/forgot-password', { email: email.trim() })
      setSentMessage(data.message)
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto max-w-md px-4 py-14 sm:py-20">
      <h1 className="page-title text-center">Forgot your password?</h1>
      <p className="mb-8 mt-2 text-center text-sm text-slate-600">Enter your email and we’ll send you a link to choose a new one.</p>
      {sentMessage ? (
        <div className="card space-y-4 shadow-lift">
          <Alert kind="success">{sentMessage}</Alert>
          <p className="text-sm text-slate-600">The link works once and expires in 30 minutes. Check your spam folder if it doesn’t arrive.</p>
          <Link to="/login" className="btn-secondary w-full">Back to log in</Link>
        </div>
      ) : (
        <form className="card space-y-4 shadow-lift" onSubmit={onSubmit} noValidate>
          <div>
            <label htmlFor="email" className="label">Email</label>
            <input id="email" type="email" className="input" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </div>
          <Alert kind="error">{error?.message}</Alert>
          <button type="submit" className="btn-primary w-full" disabled={busy || !email.trim()}>
            {busy ? 'Sending…' : 'Send reset link'}
          </button>
          <p className="text-center text-sm text-slate-600">
            Remembered it? <Link to="/login" className="tap-area font-medium text-indigo-700 hover:underline">Log in</Link>
          </p>
        </form>
      )}
    </div>
  )
}
