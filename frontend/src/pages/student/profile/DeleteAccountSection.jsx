/** FR-S-17: permanent deletion after password confirmation (everything is removed, OI-2). */
import { useState } from 'react'
import { useNavigate } from 'react-router'

import api from '../../../api/client.js'
import Alert from '../../../components/Alert.jsx'
import Modal from '../../../components/Modal.jsx'
import PasswordInput from '../../../components/PasswordInput.jsx'
import { useAuth } from '../../../hooks/useAuth.js'

export default function DeleteAccountSection() {
  const { logout } = useAuth()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [password, setPassword] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  async function onSubmit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await api.post('/students/me/delete-account', { password })
      logout()
      navigate('/', { replace: true })
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  return (
    <section className="card border-red-200" aria-labelledby="danger">
      <h2 id="danger" className="section-title text-red-800">Danger zone</h2>
      <p className="mt-1 text-sm text-slate-600">
        Deleting your account permanently removes your profile, resume, applications and activity.
      </p>
      <button type="button" className="btn-danger mt-3" onClick={() => setOpen(true)}>Delete my account</button>
      {open && (
        <Modal title="Delete your account permanently?" onClose={() => setOpen(false)}>
          <form onSubmit={onSubmit} className="space-y-4">
            <p className="text-sm text-slate-700">This cannot be undone. Enter your password to confirm.</p>
            <div>
              <label htmlFor="confirm-password" className="label">Password</label>
              <PasswordInput id="confirm-password" autoComplete="current-password"
                value={password} onChange={(e) => setPassword(e.target.value)} />
            </div>
            <Alert kind="error">{error?.message}</Alert>
            <div className="flex justify-end gap-2">
              <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>Cancel</button>
              <button type="submit" className="btn-danger" disabled={busy || !password}>{busy ? 'Deleting…' : 'Delete account'}</button>
            </div>
          </form>
        </Modal>
      )}
    </section>
  )
}
