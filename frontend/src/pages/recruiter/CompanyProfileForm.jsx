/** The editable part of the company profile; starts from the loaded recruiter record. */
import { useState } from 'react'

import api from '../../api/client.js'
import Alert from '../../components/Alert.jsx'
import FieldErrors from '../../components/FieldErrors.jsx'
import StatusBadge from '../../components/StatusBadge.jsx'

export default function CompanyProfileForm({ recruiter, onSaved }) {
  const data = recruiter
  const [form, setForm] = useState({
    job_title: data.job_title || '', website: data.company.website || '', description: data.company.description || '',
  })
  const [saveError, setSaveError] = useState(null)
  const [saved, setSavedFlag] = useState(false)
  const [busy, setBusy] = useState(false)

  const set = (field) => (e) => { setSavedFlag(false); setForm((f) => ({ ...f, [field]: e.target.value })) }

  async function onSubmit(event) {
    event.preventDefault()
    setBusy(true)
    setSaveError(null)
    try {
      const { data: updated } = await api.put('/recruiters/me', {
        job_title: form.job_title.trim() || null,
        company: { website: form.website.trim() || null, description: form.description.trim() || null },
      })
      onSaved(updated)
      setSavedFlag(true)
    } catch (err) {
      setSaveError(err)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-4">
      <div className="flex items-center justify-between gap-3">
        <h1 className="page-title">Company profile</h1>
        <StatusBadge status={data.approval_status} />
      </div>
      <form onSubmit={onSubmit} className="card space-y-4" noValidate>
        <div>
          <p className="label">Company</p>
          <p className="font-medium">{data.company.name}</p>
          <p className="text-xs text-slate-500">To change the company name, contact an admin.</p>
        </div>
        <div>
          <label htmlFor="job_title" className="label">Your job title</label>
          <input id="job_title" className="input" maxLength={100} value={form.job_title} onChange={set('job_title')} />
        </div>
        <div>
          <label htmlFor="website" className="label">Company website</label>
          <input id="website" type="url" className="input" placeholder="https://" value={form.website} onChange={set('website')} />
        </div>
        <div>
          <label htmlFor="description" className="label">About the company</label>
          <textarea id="description" className="input" rows={5} maxLength={2000} value={form.description} onChange={set('description')} />
        </div>
        <FieldErrors error={saveError} />
        {saved && <Alert kind="success">Saved. Changes appear on all your company's postings.</Alert>}
        <div className="flex justify-end">
          <button type="submit" className="btn-primary" disabled={busy}>{busy ? 'Saving…' : 'Save'}</button>
        </div>
      </form>
    </div>
  )
}
