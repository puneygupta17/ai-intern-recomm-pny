/** FR-S-05: interests, preferred cities, work mode, minimum stipend, duration, earliest start. */
import DateTimePicker from '@react-native-community/datetimepicker'
import { useRef, useState } from 'react'

import api from '../../api/client'
import Select from '../../components/Select'
import { Alert, Button, Card, Chip, ErrorAlert, Field, LoadError, Loading, Row, Screen, Txt } from '../../components/ui'
import { useApi } from '../../hooks/useApi'
import { loadMetaOptions } from '../../hooks/useMetaOptions'
import { formatDate, label, months } from '../../utils/format'

const MODES = ['any', 'remote', 'onsite', 'hybrid'].map((m) => ({ value: m, label: label(m) }))
const DURATIONS = Array.from({ length: 12 }, (_, k) => ({ value: k + 1, label: months(k + 1) }))
const MAX_STIPEND = 1000000

/** A calendar day, built from the local date parts: toISOString() would shift it to the day before in India. */
const toDay = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
const fromDay = (day) => (day ? new Date(`${day}T00:00:00`) : new Date())
const toggled = (list, id) => (list.includes(id) ? list.filter((x) => x !== id) : [...list, id])

function PreferencesForm({ profile, options }) {
  const [form, setForm] = useState({
    interest_category_ids: profile.interests.map((i) => i.id),
    preferred_city_ids: profile.preferred_cities.map((i) => i.id),
    work_mode: profile.work_mode,
    min_stipend: profile.min_stipend == null ? '' : String(profile.min_stipend),
    preferred_duration_months: profile.preferred_duration_months ?? null,
    available_from: profile.available_from ?? null,
  })
  const [picking, setPicking] = useState(false)
  const [error, setError] = useState(null)
  const [saved, setSaved] = useState(false)
  const [busy, setBusy] = useState(false)
  const sending = useRef(false)
  const update = (patch) => {
    setSaved(false)
    setForm((f) => ({ ...f, ...patch }))
  }
  const stipendText = form.min_stipend.replace(/[,\s]/g, '') // "15,000" is fine
  const stipendInvalid = stipendText !== '' && !(/^\d+$/.test(stipendText) && Number(stipendText) <= MAX_STIPEND)

  async function save() {
    if (sending.current) return
    sending.current = true
    setBusy(true)
    setError(null)
    setSaved(false)
    try {
      await api.put('/students/me/preferences', { ...form, min_stipend: stipendText === '' ? null : Number(stipendText) })
      setSaved(true)
    } catch (err) {
      setError(err)
    } finally {
      sending.current = false
      setBusy(false)
    }
  }

  const chips = (items, field) => (
    <Row>
      {items.map((i) => (
        <Chip key={i.id} text={i.name} selected={form[field].includes(i.id)} onPress={() => !busy && update({ [field]: toggled(form[field], i.id) })} />
      ))}
    </Row>
  )

  return (
    <Screen>
      <Txt size="small" colour="muted">Your preferred cities, work mode, stipend and duration affect how recommendations are ranked.</Txt>
      <Card title="Interests">{chips(options.categories, 'interest_category_ids')}</Card>
      <Card title="Preferred cities">
        <Txt size="small" colour="muted">Remote internships always count as a location match.</Txt>
        {chips(options.cities, 'preferred_city_ids')}
      </Card>
      <Card title="Preferences">
        <Select label="Work mode" empty={null} options={MODES} value={form.work_mode} onChange={(v) => update({ work_mode: v })} disabled={busy} />
        <Field label="Minimum stipend (₹/month)" keyboardType="number-pad" maxLength={9} value={form.min_stipend} editable={!busy}
          onChangeText={(v) => update({ min_stipend: v })} invalid={stipendInvalid} hint={stipendInvalid ? 'Enter a whole number up to 10,00,000.' : undefined} />
        <Select label="Preferred duration" empty="No preference" options={DURATIONS} value={form.preferred_duration_months}
          onChange={(v) => update({ preferred_duration_months: v })} disabled={busy} />
        <Txt size="small" bold>Available from</Txt>
        <Row>
          <Button kind="secondary" title={form.available_from ? formatDate(form.available_from) : 'Choose a date'} disabled={busy}
            accessibilityLabel={`Available from: ${form.available_from ? formatDate(form.available_from) : 'not set'}`} onPress={() => setPicking(true)} />
          {form.available_from && <Button kind="link" title="Clear" accessibilityLabel="Clear available from" disabled={busy} onPress={() => update({ available_from: null })} />}
        </Row>
        {picking && (
          <DateTimePicker mode="date" value={fromDay(form.available_from)}
            onValueChange={(_event, date) => { setPicking(false); update({ available_from: toDay(date) }) }} onDismiss={() => setPicking(false)} />
        )}
      </Card>
      <ErrorAlert error={error} />
      {saved && <Alert kind="success">Preferences saved.</Alert>}
      <Button title={busy ? 'Saving…' : 'Save preferences'} busy={busy} disabled={stipendInvalid} onPress={save} />
    </Screen>
  )
}

export default function Preferences() {
  const { data, error, reload } = useApi(async (signal) => {
    const [profile, options] = await Promise.all([api.get('/students/me/profile', { signal }), loadMetaOptions()])
    return { profile: profile.data, options }
  }, [])
  if (data) return <PreferencesForm profile={data.profile} options={data.options} />
  return error ? <LoadError error={error} onRetry={reload} /> : <Loading />
}
