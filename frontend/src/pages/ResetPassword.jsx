/** Choose a new password from the emailed link (/reset-password?token=…). */
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'

import api from '../api/client.js'
import Alert from '../components/Alert.jsx'
import FieldErrors from '../components/FieldErrors.jsx'
import PasswordInput from '../components/PasswordInput.jsx'

export default function ResetPassword() {
  const [params] = useSearchParams()
  const token = params.get('token') || ''
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState(null)
  const [done, setDone] = useState(false)
  const [busy, setBusy] = useState(false)

  const tooShort = password.length > 0 && password.length < 8
  const mismatch = confirm.length > 0 && confirm !== password

  async function onSubmit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await api.post('/auth/reset-password', { token, password })
      setDone(true)
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  if (!token) {
    return (
      <div className="mx-auto max-w-md px-4 py-14 sm:py-20">
        <h1 className="page-title text-center">Reset link missing</h1>
        <p className="mb-8 mt-2 text-center text-sm text-slate-600">Open the link from your email, or request a new one.</p>
        <p className="max-lg:text-center"><Link to="/forgot-password" className="btn-primary">Request a reset link</Link></p>
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-md px-4 py-14 sm:py-20">
      <h1 className="page-title text-center">Choose a new password</h1>
      <p className="mb-8 mt-2 text-center text-sm text-slate-600">Use at least 8 characters. You’ll be logged out everywhere else.</p>
      {done ? (
        <div className="card space-y-4 shadow-lift">
          <Alert kind="success">Your password has been changed. You can log in now.</Alert>
          <Link to="/login" className="btn-primary w-full">Log in</Link>
        </div>
      ) : (
        <form className="card space-y-4 shadow-lift" onSubmit={onSubmit} noValidate>
          <div>
            <label htmlFor="password" className="label">New password</label>
            <PasswordInput id="password" autoComplete="new-password" required minLength={8}
              aria-invalid={tooShort} aria-describedby={tooShort ? 'password-error' : undefined}
              value={password} onChange={(e) => setPassword(e.target.value)} />
            {tooShort && <p id="password-error" className="mt-1 text-sm text-red-700">At least 8 characters.</p>}
          </div>
          <div>
            <label htmlFor="confirm" className="label">Confirm new password</label>
            <PasswordInput id="confirm" autoComplete="new-password" required
              aria-invalid={mismatch} aria-describedby={mismatch ? 'confirm-error' : undefined}
              value={confirm} onChange={(e) => setConfirm(e.target.value)} />
            {mismatch && <p id="confirm-error" className="mt-1 text-sm text-red-700">The passwords don’t match.</p>}
          </div>
          <FieldErrors error={error} />
          {error?.code === 'INVALID_RESET_TOKEN' && (
            <Link to="/forgot-password" className="btn-link text-sm">Request a new link</Link>
          )}
          <button type="submit" className="btn-primary w-full" disabled={busy || password.length < 8 || password !== confirm}>
            {busy ? 'Saving…' : 'Change password'}
          </button>
        </form>
      )}
    </div>
  )
}
