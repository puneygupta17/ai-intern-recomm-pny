/** Wireframe §8.3: one form for students and recruiters (FR-S-01, FR-R-01). Admins can't register (BR-07). */
import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'

import FieldErrors from '../components/FieldErrors.jsx'
import PasswordInput from '../components/PasswordInput.jsx'
import { homeFor, useAuth } from '../hooks/useAuth.js'

export default function Register() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [role, setRole] = useState(params.get('role') === 'recruiter' ? 'recruiter' : 'student')
  const [form, setForm] = useState({ full_name: '', email: '', password: '', company: '', website: '', about: '', job_title: '' })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const set = (field) => (event) => setForm((f) => ({ ...f, [field]: event.target.value }))
  const tooShort = form.password.length > 0 && form.password.length < 8

  async function onSubmit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    const payload = { role, full_name: form.full_name.trim(), email: form.email.trim(), password: form.password }
    if (role === 'recruiter') {
      payload.company = { name: form.company.trim(), website: form.website.trim() || null, description: form.about.trim() || null }
      payload.job_title = form.job_title.trim() || null
    }
    try {
      const user = await register(payload)
      navigate(homeFor(user.role), { replace: true })
    } catch (err) {
      // The account was made; trying again here would only say that the e-mail is taken.
      if (err.registered) {
        navigate('/login', { replace: true, state: { registered: payload.email } })
        return
      }
      setError(err)
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto max-w-md px-4 py-14 sm:py-20">
      <h1 className="page-title text-center">Create your account</h1>
      <p className="mb-8 mt-2 text-center text-sm text-slate-600">For internships in India only.</p>
      <form className="card space-y-4" onSubmit={onSubmit} noValidate>
        <fieldset>
          <legend className="label">I am a</legend>
          <div className="flex gap-6">
            {['student', 'recruiter'].map((r) => (
              <label key={r} className="flex items-center gap-2 text-sm pointer-coarse:min-h-11">
                <input type="radio" name="role" value={r} checked={role === r} onChange={() => setRole(r)} className="accent-indigo-600 pointer-coarse:size-5" />
                {r === 'student' ? 'Student' : 'Recruiter'}
              </label>
            ))}
          </div>
          <p className="mt-2 text-xs text-slate-500">
            {role === 'student' ? 'Find internships located in India, or remote within India.'
              : 'Post internships located in India, or remote within India.'}
          </p>
        </fieldset>
        <div>
          <label htmlFor="full_name" className="label">Full name</label>
          <input id="full_name" className="input" autoComplete="name" value={form.full_name} onChange={set('full_name')} required />
        </div>
        <div>
          <label htmlFor="reg-email" className="label">Email</label>
          <input id="reg-email" type="email" className="input" autoComplete="email" value={form.email} onChange={set('email')} required />
        </div>
        <div>
          <label htmlFor="reg-password" className="label">Password</label>
          <PasswordInput
            id="reg-password" autoComplete="new-password" value={form.password}
            onChange={set('password')} aria-invalid={tooShort} aria-describedby="password-hint" required
          />
          <p id="password-hint" className={`mt-1 text-xs ${tooShort ? 'text-red-700' : 'text-slate-500'}`}>At least 8 characters.</p>
        </div>

        {role === 'recruiter' && (
          <div className="space-y-4 border-t border-slate-200 pt-4">
            <p className="text-sm text-slate-600">An admin checks every recruiter account before it can post internships.</p>
            <div>
              <label htmlFor="company" className="label">Company name</label>
              <input id="company" className="input" autoComplete="organization" value={form.company} onChange={set('company')} required />
            </div>
            <div>
              <label htmlFor="website" className="label">Company website (optional)</label>
              <input id="website" type="url" className="input" placeholder="https://" value={form.website} onChange={set('website')} />
            </div>
            <div>
              <label htmlFor="about" className="label">About the company (optional)</label>
              <textarea id="about" className="input" rows={3} maxLength={2000} value={form.about} onChange={set('about')} />
            </div>
            <div>
              <label htmlFor="job_title" className="label">Your job title (optional)</label>
              <input id="job_title" className="input" value={form.job_title} onChange={set('job_title')} />
            </div>
          </div>
        )}

        <FieldErrors error={error} />
        <button
          type="submit" className="btn-primary w-full"
          disabled={busy || !form.full_name || !form.email || form.password.length < 8 || (role === 'recruiter' && !form.company)}
        >
          {busy ? 'Creating account…' : 'Create account'}
        </button>
        <p className="text-center text-sm text-slate-600">
          Already registered? <Link to="/login" className="tap-area font-medium text-indigo-700 hover:underline">Log in</Link>
        </p>
      </form>
    </div>
  )
}
