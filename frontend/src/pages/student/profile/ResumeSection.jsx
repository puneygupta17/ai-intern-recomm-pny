/**
 * FR-S-06/07/16 (sequence §4.2): upload a PDF, review the skills found, confirm. Nothing is added to the
 * profile until the student confirms (BR-06); confirmed skills are added to the existing ones.
 */
import { useRef, useState } from 'react'

import api, { downloadFile } from '../../../api/client.js'
import Alert from '../../../components/Alert.jsx'
import Modal from '../../../components/Modal.jsx'
import SkillPicker from '../../../components/SkillPicker.jsx'
import { formatDate } from '../../../utils/format.js'

const MAX_MB = 5

export default function ResumeSection({ profile, onSaved, onChanged }) {
  const fileInput = useRef(null)
  const [extracted, setExtracted] = useState(null) // skills found in the last upload, awaiting confirmation
  const [chosen, setChosen] = useState([])
  const [reviewing, setReviewing] = useState(true) // Cancel hides the list; it can be reopened
  const [error, setError] = useState(null)
  const [message, setMessage] = useState(null)
  const [busy, setBusy] = useState(false)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const resume = profile.resume
  const have = new Set(profile.skills.map((s) => s.skill.id))

  async function onFile(event) {
    const file = event.target.files[0]
    event.target.value = '' // allow choosing the same file again
    if (!file) return
    setError(null)
    setMessage(null)
    if (!file.name.toLowerCase().endsWith('.pdf')) return setError({ message: 'Please choose a PDF file.' })
    if (file.size > MAX_MB * 1024 * 1024) return setError({ message: `The file is larger than ${MAX_MB} MB.` })
    const body = new FormData()
    body.append('file', file)
    setBusy(true)
    try {
      const { data } = await api.post('/students/me/resume', body)
      const fresh = data.extracted_skills.filter((s) => !have.has(s.id))
      setExtracted(data.extracted_skills)
      setChosen(fresh)
      setReviewing(true)
      onChanged()
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  async function confirm() {
    setBusy(true)
    setError(null)
    try {
      const { data } = await api.post('/students/me/resume/confirm', { skill_ids: chosen.map((s) => s.id) })
      onSaved(data)
      setMessage(`${chosen.length} skill${chosen.length === 1 ? '' : 's'} added to your profile.`)
      setExtracted(null)
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  async function remove() {
    setConfirmDelete(false)
    setBusy(true)
    try {
      await api.delete('/students/me/resume')
      setExtracted(null)
      setMessage('Resume deleted. Your skills are unchanged.')
      onChanged()
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  const toggle = (skill) =>
    setChosen((c) => (c.some((s) => s.id === skill.id) ? c.filter((s) => s.id !== skill.id) : [...c, skill]))

  return (
    <section className="card" aria-labelledby="resume" aria-busy={busy}>
      <h2 id="resume" className="section-title mb-1">Resume</h2>
      <p className="mb-4 text-sm text-slate-600">
        PDF with selectable text, up to {MAX_MB} MB. We read it to suggest skills; the text itself is not stored.
      </p>
      {resume ? (
        <p className="text-sm">
          <span className="font-medium wrap-anywhere">{resume.original_filename}</span> · {Math.max(1, Math.round(resume.size_bytes / 1024))} KB ·{' '}
          {resume.page_count} page{resume.page_count === 1 ? '' : 's'} · uploaded {formatDate(resume.uploaded_at)}
        </p>
      ) : (
        <p className="text-sm text-slate-600">No resume uploaded.</p>
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        <input ref={fileInput} id="resume-file" type="file" aria-label="Resume PDF" accept="application/pdf,.pdf" className="sr-only" onChange={onFile} />
        <button type="button" className="btn-primary" disabled={busy} onClick={() => fileInput.current.click()}>
          {busy ? 'Working…' : resume ? 'Replace resume' : 'Upload resume'}
        </button>
        {resume && (
          <>
            <button type="button" className="btn-secondary" disabled={busy}
              onClick={() => downloadFile('/students/me/resume/file', resume.original_filename).catch(setError)}>
              Download
            </button>
            <button type="button" className="btn-secondary" disabled={busy} onClick={() => setConfirmDelete(true)}>Delete</button>
          </>
        )}
      </div>

      <div className="mt-3 space-y-2 max-lg:empty:hidden">
        {error && <Alert kind="error">{error.message}</Alert>}
        <Alert kind="success">{message}</Alert>
      </div>

      {extracted && !reviewing && (
        <button type="button" className="btn-link mt-3" onClick={() => setReviewing(true)}>Review skills found in your resume</button>
      )}

      {extracted && reviewing && (
        <div className="mt-4 rounded-md border border-indigo-200 bg-indigo-50/50 p-4">
          <h3 className="font-medium">We found these skills — confirm before adding</h3>
          {extracted.length > 0 && <p className="mt-1 text-sm text-slate-600">Untick anything that isn’t one of your skills.</p>}
          {extracted.length === 0 && <p className="mt-1 text-sm text-slate-600">No dictionary skills were found. Add skills yourself below.</p>}
          <ul className="mt-3 flex flex-wrap gap-2" aria-label="Skills found in your resume">
            {extracted.map((s) =>
              have.has(s.id) ? (
                <li key={s.id} className="rounded-full bg-slate-100 px-3 py-1 text-sm text-slate-600">{s.name} (already on profile)</li>
              ) : (
                <li key={s.id}>
                  <label className="flex cursor-pointer items-center gap-1.5 rounded-full border border-slate-300 bg-surface px-3 py-1 text-sm pointer-coarse:min-h-11">
                    <input type="checkbox" className="shrink-0 accent-indigo-600" checked={chosen.some((c) => c.id === s.id)} onChange={() => toggle(s)} />
                    {s.name}
                  </label>
                </li>
              ),
            )}
          </ul>
          <div className="mt-3">
            <SkillPicker label="Add another skill" selected={chosen.filter((c) => !extracted.some((e) => e.id === c.id))}
              exclude={[...have, ...chosen.map((c) => c.id)]} onAdd={(s) => setChosen((c) => [...c, s])} onRemove={toggle} />
          </div>
          <div className="mt-4 flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setReviewing(false)}>Cancel</button>
            <button type="button" className="btn-primary" disabled={busy || chosen.length === 0} onClick={confirm}>
              Add {chosen.length} skill{chosen.length === 1 ? '' : 's'}
            </button>
          </div>
        </div>
      )}

      {confirmDelete && (
        <Modal title="Delete your resume?" onClose={() => setConfirmDelete(false)}>
          <p className="text-sm text-slate-700">The file is removed. Skills already on your profile stay.</p>
          <div className="mt-5 flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setConfirmDelete(false)}>Cancel</button>
            <button type="button" className="btn-danger" onClick={remove}>Delete resume</button>
          </div>
        </Modal>
      )}
    </section>
  )
}
