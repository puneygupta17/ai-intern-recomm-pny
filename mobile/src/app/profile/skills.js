/** FR-S-04: add or remove dictionary skills, with an optional proficiency. Every change is saved at once. */
import { useRef, useState } from 'react'
import { View } from 'react-native'

import api from '../../api/client'
import Select from '../../components/Select'
import SkillSearch from '../../components/SkillSearch'
import { Alert, Button, Card, ErrorAlert, LoadError, Loading, Row, Screen, Txt } from '../../components/ui'
import { useApi } from '../../hooks/useApi'

const LEVELS = [
  { value: 'beginner', label: 'Beginner' },
  { value: 'intermediate', label: 'Intermediate' },
  { value: 'advanced', label: 'Advanced' },
]

export default function Skills() {
  const { data: profile, error: loadError, reload, setData } = useApi((signal) => api.get('/students/me/profile', { signal }).then((r) => r.data), [])
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const sending = useRef(false) // each save sends the whole list, so two at once could undo each other

  if (!profile) return loadError ? <LoadError error={loadError} onRetry={reload} /> : <Loading />
  const skills = profile.skills.map((s) => ({ ...s.skill, proficiency: s.proficiency, source: s.source }))

  async function save(next) {
    if (sending.current) return
    sending.current = true
    setBusy(true)
    setError(null)
    try {
      const { data } = await api.put('/students/me/skills', { skills: next.map((s) => ({ skill_id: s.id, proficiency: s.proficiency || null })) })
      setData(data)
    } catch (err) {
      setError(err)
    } finally {
      sending.current = false
      setBusy(false)
    }
  }

  return (
    <Screen>
      <Card>
        <Txt size="small" colour="muted">Changes are saved as you make them.</Txt>
        <SkillSearch label="Add a skill" exclude={skills.map((s) => s.id)} disabled={busy} onAdd={(skill) => save([...skills, skill])} />
        <ErrorAlert error={error} />
        {busy && <Txt size="small" colour="muted" accessibilityLiveRegion="polite">Saving…</Txt>}
      </Card>
      {skills.length === 0 && <Alert>No skills yet. Add a few, or upload your resume and confirm the skills we find.</Alert>}
      {skills.map((s) => (
        <Card key={s.id}>
          <Row style={{ justifyContent: 'space-between', flexWrap: 'nowrap' }}>
            <View style={{ flex: 1 }}>
              <Txt bold>{s.name}</Txt>
              {s.source === 'resume' && <Txt size="small" colour="muted">from resume</Txt>}
            </View>
            <Button kind="secondary" title="Remove" accessibilityLabel={`Remove ${s.name}`} disabled={busy} onPress={() => save(skills.filter((x) => x.id !== s.id))} />
          </Row>
          <Select label={`Proficiency in ${s.name}`} empty="Not set" options={LEVELS} value={s.proficiency} disabled={busy}
            onChange={(level) => save(skills.map((x) => (x.id === s.id ? { ...x, proficiency: level } : x)))} />
        </Card>
      ))}
    </Screen>
  )
}
