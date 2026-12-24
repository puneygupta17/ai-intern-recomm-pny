/** FR-S-03: institution, degree, branch, year, graduation year, CGPA (0–10, two decimals). */
import { useRef, useState } from 'react'

import api from '../../api/client'
import Select from '../../components/Select'
import { Alert, Button, Card, ErrorAlert, Field, LoadError, Loading, Screen } from '../../components/ui'
import { useApi } from '../../hooks/useApi'
import { loadMetaOptions } from '../../hooks/useMetaOptions'

/** Typed text → number; null when empty, NaN when it is not a plain number. Accepts a decimal comma. */
function toNumber(text) {
  const t = text.trim().replace(',', '.')
  if (t === '') return null
  return /^\d+(\.\d*)?$|^\.\d+$/.test(t) ? Number(t) : NaN
}

const toOptions = (items) => items.map((i) => ({ value: i.id, label: i.name }))
const YEARS = [1, 2, 3, 4, 5].map((y) => ({ value: y, label: `Year ${y}` }))

function EducationForm({ profile, options }) {
  const [form, setForm] = useState({
    institution: profile.institution ?? '',
    degree_id: profile.degree?.id ?? null,
    branch_id: profile.branch?.id ?? null,
    year_of_study: profile.year_of_study ?? null,
    graduation_year: profile.graduation_year == null ? '' : String(profile.graduation_year),
    cgpa: profile.cgpa == null ? '' : String(profile.cgpa),
  })
  const [error, setError] = useState(null)
  const [saved, setSaved] = useState(false)
  const [busy, setBusy] = useState(false)
  const sending = useRef(false) // blocks a second tap before the button is redrawn as disabled
  const set = (field) => (value) => {
    setSaved(false)
    setForm((f) => ({ ...f, [field]: value }))
  }

  const cgpa = toNumber(form.cgpa)
  const graduation = toNumber(form.graduation_year)
  const cgpaInvalid = cgpa !== null && !(cgpa >= 0 && cgpa <= 10)
  const graduationInvalid = graduation !== null && !(Number.isInteger(graduation) && graduation >= 2000 && graduation <= 2100)

  async function save() {
    if (sending.current) return
    sending.current = true
    setBusy(true)
    setError(null)
    setSaved(false)
    try {
      await api.put('/students/me/profile', { ...form, institution: form.institution.trim() || null, graduation_year: graduation, cgpa })
      setSaved(true)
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
        <Field label="Institution" maxLength={150} value={form.institution} onChangeText={set('institution')} editable={!busy} />
        <Select label="Degree" empty="Not set" options={toOptions(options.degrees)} value={form.degree_id} onChange={set('degree_id')} disabled={busy} />
        <Select label="Branch" empty="Not set" options={toOptions(options.branches)} value={form.branch_id} onChange={set('branch_id')} disabled={busy} />
        <Select label="Year of study" empty="Not set" options={YEARS} value={form.year_of_study} onChange={set('year_of_study')} disabled={busy} />
        <Field label="Graduation year" keyboardType="number-pad" maxLength={4} value={form.graduation_year} onChangeText={set('graduation_year')}
          invalid={graduationInvalid} hint="Between 2000 and 2100." editable={!busy} />
        <Field label="CGPA (out of 10)" keyboardType="decimal-pad" maxLength={6} value={form.cgpa} onChangeText={set('cgpa')}
          invalid={cgpaInvalid} hint="Between 0.00 and 10.00." editable={!busy} />
        <ErrorAlert error={error} />
        {saved && <Alert kind="success">Education saved.</Alert>}
        <Button title={busy ? 'Saving…' : 'Save education'} busy={busy} disabled={cgpaInvalid || graduationInvalid} onPress={save} />
      </Card>
    </Screen>
  )
}

export default function Education() {
  const { data, error, reload } = useApi(async (signal) => {
    const [profile, options] = await Promise.all([api.get('/students/me/profile', { signal }), loadMetaOptions()])
    return { profile: profile.data, options }
  }, [])
  if (data) return <EducationForm profile={data.profile} options={data.options} />
  return error ? <LoadError error={error} onRetry={reload} /> : <Loading />
}
