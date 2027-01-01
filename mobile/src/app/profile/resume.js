/**
 * FR-S-06/07/16: upload a PDF, review the skills found, confirm. Nothing is added to the profile until the
 * student confirms (BR-06); confirmed skills are added to the existing ones.
 */
import * as DocumentPicker from 'expo-document-picker'
import { useRef, useState } from 'react'

import api from '../../api/client'
import SkillSearch from '../../components/SkillSearch'
import { Alert, Button, Card, Chip, ErrorAlert, LoadError, Loading, Row, Screen, Txt } from '../../components/ui'
import { deletePickedFile } from '../../files'
import { useApi } from '../../hooks/useApi'
import { formatDate } from '../../utils/format'

const MAX_MB = 5
const count = (n) => `${n} skill${n === 1 ? '' : 's'}`

export default function Resume() {
  const { data: profile, error: loadError, reload, setData } = useApi((signal) => api.get('/students/me/profile', { signal }).then((r) => r.data), [])
  const [extracted, setExtracted] = useState(null) // skills found in the last upload, awaiting confirmation
  const [chosen, setChosen] = useState([])
  const [reviewing, setReviewing] = useState(true) // Cancel hides the list; it can be reopened
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [error, setError] = useState(null)
  const [message, setMessage] = useState(null)
  const [busy, setBusy] = useState(false)
  const working = useRef(false)

  if (!profile) return loadError ? <LoadError error={loadError} onRetry={reload} /> : <Loading />
  const { resume } = profile
  const have = new Set(profile.skills.map((s) => s.skill.id))
  const added = chosen.filter((s) => !extracted?.some((e) => e.id === s.id))

  /** One action at a time, with its error shown on the page. */
  async function run(action) {
    if (working.current) return
    working.current = true
    setBusy(true)
    setError(null)
    setMessage(null)
    try {
      await action()
    } catch (err) {
      setError({ ...err, message: err?.message || 'Something went wrong. Please try again.' })
    } finally {
      working.current = false
      setBusy(false)
    }
  }

  const upload = () => run(async () => {
    const picked = await DocumentPicker.getDocumentAsync({ type: 'application/pdf', multiple: false, copyToCacheDirectory: true })
    if (picked.canceled) return
    const file = picked.assets[0]
    try {
      if (!file.name.toLowerCase().endsWith('.pdf')) throw { message: 'Please choose a PDF file.' }
      if (file.size > MAX_MB * 1024 * 1024) throw { message: `The file is larger than ${MAX_MB} MB.` }
      const body = new FormData()
      body.append('file', { uri: file.uri, name: file.name, type: 'application/pdf' }) // React Native reads the file from its uri
      const { data } = await api.post('/students/me/resume', body, { headers: { 'Content-Type': 'multipart/form-data' } })
      setExtracted(data.extracted_skills)
      setChosen(data.extracted_skills.filter((s) => !have.has(s.id)))
      setReviewing(true)
      setConfirmDelete(false)
      setData((p) => ({ ...p, resume: data.resume }))
    } finally {
      deletePickedFile(file.uri) // the picker's copy of the resume must not stay on the phone
    }
  })

  const confirm = () => run(async () => {
    const { data } = await api.post('/students/me/resume/confirm', { skill_ids: chosen.map((s) => s.id) })
    setData(data)
    setExtracted(null)
    setMessage(`${count(chosen.length)} added to your profile.`)
  })

  const remove = () => run(async () => {
    setConfirmDelete(false)
    await api.delete('/students/me/resume')
    setData((p) => ({ ...p, resume: null }))
    setExtracted(null)
    setMessage('Resume deleted. Your skills are unchanged.')
  })

  const toggle = (skill) => {
    if (busy) return
    setChosen((list) => (list.some((s) => s.id === skill.id) ? list.filter((s) => s.id !== skill.id) : [...list, skill]))
  }

  return (
    <Screen>
      <Card>
        <Txt size="small" colour="muted">PDF with selectable text, up to {MAX_MB} MB. We read it to suggest skills; the text itself is not stored.</Txt>
        {resume ? (
          <Txt size="small">
            <Txt size="small" bold>{resume.original_filename}</Txt>
            {` · ${Math.max(1, Math.round(resume.size_bytes / 1024))} KB · ${resume.page_count} page${resume.page_count === 1 ? '' : 's'} · uploaded ${formatDate(resume.uploaded_at)}`}
          </Txt>
        ) : <Txt size="small">No resume uploaded.</Txt>}
        <Button title={busy ? 'Working…' : resume ? 'Replace resume' : 'Upload resume'} busy={busy} onPress={upload} />
        {resume && !confirmDelete && <Button kind="secondary" title="Delete resume" disabled={busy} onPress={() => setConfirmDelete(true)} />}
        <ErrorAlert error={error} />
        <Alert kind="success">{message}</Alert>
      </Card>

      {confirmDelete && (
        <Card title="Delete your resume?">
          <Txt size="small">The file is removed. Skills already on your profile stay.</Txt>
          <Row>
            <Button kind="secondary" title="Keep resume" style={{ flex: 1 }} onPress={() => setConfirmDelete(false)} />
            <Button kind="danger" title="Yes, delete" style={{ flex: 1 }} disabled={busy} onPress={remove} />
          </Row>
        </Card>
      )}

      {extracted && !reviewing && <Button kind="link" title="Review skills found in your resume" onPress={() => setReviewing(true)} />}
      {extracted && reviewing && (
        <Card title="We found these skills — confirm before adding">
          <Txt size="small" colour="muted">
            {extracted.length ? 'Untick anything that isn’t one of your skills.' : 'No dictionary skills were found. Add skills yourself below.'}
          </Txt>
          <Row>
            {extracted.map((s) => (have.has(s.id)
              ? <Chip key={s.id} text={`${s.name} (already on profile)`} />
              : <Chip key={s.id} text={s.name} selected={chosen.some((x) => x.id === s.id)} onPress={() => toggle(s)} />))}
            {added.map((s) => <Chip key={s.id} text={s.name} selected onPress={() => toggle(s)} />)}
          </Row>
          <SkillSearch label="Add another skill" exclude={[...have, ...chosen.map((s) => s.id)]} disabled={busy} onAdd={toggle} />
          <Row>
            <Button kind="secondary" title="Cancel" style={{ flex: 1 }} disabled={busy} onPress={() => setReviewing(false)} />
            <Button title={`Add ${count(chosen.length)}`} style={{ flex: 1 }} disabled={busy || chosen.length === 0} onPress={confirm} />
          </Row>
        </Card>
      )}
    </Screen>
  )
}
