/** One internship: details, eligibility, skill gap, score breakdown and apply (FR-S-09, FR-S-14). */
import { router, useLocalSearchParams } from 'expo-router'
import * as WebBrowser from 'expo-web-browser'
import { useRef, useState } from 'react'
import { View } from 'react-native'

import api from '../../api/client'
import FieldArt from '../../components/FieldArt'
import { Meta, ScoreBar, Skills } from '../../components/internships'
import { Alert, Button, Card, ErrorAlert, Field, LoadError, Loading, Message, Row, Screen, Txt } from '../../components/ui'
import { useApi } from '../../hooks/useApi'
import { useReloadOnFocus } from '../../hooks/useReloadOnFocus'
import { formatDate, listedLocation } from '../../utils/format'
import { setSaved, SOURCES } from '../../utils/internships'
import { boardUrl, isImported, sourceName } from '../../utils/sources'

// A link from outside the app may carry anything, and the id becomes part of the API address.
const isId = (id) => /^[1-9]\d{0,8}$/.test(id)

const names = (items) => (items.length ? items.map((x) => x.name).join(', ') : 'any')

export default function InternshipDetail() {
  const params = useLocalSearchParams()
  const { id } = params
  const source = SOURCES.includes(params.source) ? params.source : 'direct'
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [saving, setSaving] = useState(false)
  const [applied, setApplied] = useState(false)
  const [actionError, setActionError] = useState(null)
  const sending = useRef(false) // a second tap can arrive before the button is drawn as disabled
  const [refused, setRefused] = useState(null) // the details on screen when the server refused an application

  const { data: i, error, loading, reload, setData } = useApi(async (signal) => {
    if (!isId(id)) throw { status: 404, code: 'NOT_FOUND', message: 'Internship not found.', details: null }
    const [detail, gap] = await Promise.all([
      api.get(`/internships/${id}`, { params: { source }, signal }),
      api.get(`/internships/${id}/skill-gap`, { signal }),
    ])
    return { ...detail.data, gap: gap.data }
  }, [id, source])
  useReloadOnFocus(reload)

  if (error?.status === 404) return <Message title="Internship not found" message="It may have been removed or is not published." />
  if (!i) return error ? <LoadError error={error} onRetry={reload} /> : <Loading />

  const e = i.explanation
  const score = e && Object.values(e.contributions).reduce((a, b) => a + b, 0)
  const imported = isImported(i.source)
  const onBoard = Boolean(boardUrl(i.source)) // listed on a separate job board, not on the company's own site
  // An imported posting with no rules does not mean "open to all": the source board just doesn't list them.
  const unlisted = imported && !i.eligible_degrees.length && !i.eligible_branches.length && !i.eligible_years.length && i.min_cgpa == null
  const canApply = i.eligibility.eligible && !i.applied && refused !== i

  async function toggleSave() {
    setSaving(true)
    setActionError(null)
    try {
      await setSaved(i.id, !i.saved, source)
      setData((d) => ({ ...d, saved: !i.saved }))
    } catch (err) {
      setActionError(err)
    } finally {
      setSaving(false)
    }
  }

  async function apply() {
    if (sending.current) return
    sending.current = true
    setBusy(true)
    setActionError(null)
    try {
      const { data: application } = await api.post(`/internships/${i.id}/applications`, { cover_note: note.trim() || null }, { params: { source } })
      setData((d) => ({ ...d, applied: true, application_id: application.id,
        eligibility: { eligible: false, reasons: [{ rule: 'APPLIED', message: 'You have already applied.' }] } }))
      setApplied(true)
    } catch (err) {
      setActionError(err)
      // Refused, not merely unsent: stop offering Apply and ask what has changed.
      if ([403, 404, 409].includes(err.status)) {
        setRefused(i)
        reload()
      }
    } finally {
      sending.current = false
      setBusy(false)
    }
  }

  const openListing = () => WebBrowser.openBrowserAsync(i.external_url).catch(() =>
    setActionError({ message: 'Could not open the browser on this phone.' }))

  const saveButton = (
    <Button kind="secondary" title={i.saved ? '★ Saved' : '☆ Save'} accessibilityLabel={i.saved ? 'Unsave this internship' : 'Save this internship'}
      busy={saving} style={{ flexGrow: 1 }} onPress={toggleSave} />
  )

  return (
    <Screen onRefresh={reload} refreshing={loading}>
      <FieldArt name={i.category.name} width={64} height={64} radius={16} />
      <View style={{ gap: 8 }}>
        <Txt size="title">{i.title}</Txt>
        <Txt bold>{i.company.name} · {i.category.name}</Txt>
        <Meta internship={i} />
        {listedLocation(i) && <Txt size="small" colour="muted">Location as listed: {listedLocation(i)}</Txt>}
        {!imported && i.start_date && (
          <Txt size="small" colour="muted">Starts {formatDate(i.start_date)} · {i.openings} opening{i.openings === 1 ? '' : 's'}</Txt>
        )}
        {e && <Txt size="heading" colour="link" accessibilityRole="text">{`${Math.round(score * 100)}% match`}</Txt>}
      </View>
      <ErrorAlert error={error} />

      {i.eligibility.eligible && unlisted ? (
        <Alert>Eligibility not listed, check {onBoard ? `the listing on ${sourceName(i.source)}` : 'the company’s page'}.</Alert>
      ) : i.eligibility.eligible ? (
        <Alert kind="success">✓ You meet the eligibility requirements.</Alert>
      ) : i.applied ? (
        <>
          <Alert>✓ You have applied.</Alert>
          <Button kind="secondary" title="Track your application" onPress={() => router.navigate('/applications')} />
        </>
      ) : (
        <Alert kind="warning">✗ Not eligible: {i.eligibility.reasons.map((r) => r.message).join(' ')} Applying is disabled.</Alert>
      )}
      {!e && i.eligibility.eligible && (
        <>
          <Alert>Complete your profile with skills or interests to see your match score.</Alert>
          <Button kind="secondary" title="Complete your profile" onPress={() => router.navigate('/profile')} />
        </>
      )}

      <Card title="Your skill gap">
        <Skills title="Required skills you have" skills={i.gap.matched_required} tone="have" />
        <Skills title="Required skills you are missing" skills={i.gap.missing_required} tone="missing" />
        <Skills title="Preferred skills you have" skills={i.gap.matched_preferred} tone="have" />
        <Skills title="Preferred skills you are missing" skills={i.gap.missing_preferred} tone="missing" />
        {i.gap.missing_required.length + i.gap.missing_preferred.length === 0 && <Txt size="small" colour="onSuccess">You have every listed skill.</Txt>}
      </Card>

      {e && (
        <Card title="Score breakdown">
          <View style={{ gap: 4 }}>{e.reasons.map((r) => <Txt key={r.component} size="small">• {r.text}</Txt>)}</View>
          <ScoreBar contributions={e.contributions} numbers />
          <Txt size="small" bold>Total {score.toFixed(2)}</Txt>
        </Card>
      )}

      <Card title="About the role">
        <Txt selectable>{i.description}</Txt>
        <Txt size="small" bold>Eligibility</Txt>
        {unlisted ? <Txt size="small">Not listed for this posting.</Txt> : (
          <View style={{ gap: 4 }}>
            <Txt size="small">• Degrees: {names(i.eligible_degrees)}</Txt>
            <Txt size="small">• Branches: {names(i.eligible_branches)}</Txt>
            <Txt size="small">• Years of study: {i.eligible_years.length ? i.eligible_years.join(', ') : 'any'}</Txt>
            <Txt size="small">• Minimum CGPA: {i.min_cgpa ?? 'none'}</Txt>
          </View>
        )}
      </Card>

      <Card title="Apply">
        {applied && <Alert kind="success">Application sent. You can follow it under My applications.</Alert>}
        <ErrorAlert error={actionError} />
        {imported ? (
          <>
            <Txt size="small">
              {onBoard
                ? `This internship by ${i.company.name} is listed on ${sourceName(i.source)}, a remote-job board, so you apply there.`
                : `This internship is listed from ${i.company.name}’s own careers site, so you apply there.`}
              {' '}Matching and the skill gap above still apply.
            </Txt>
            <Row>
              {saveButton}
              <Button title={`Apply on ${onBoard ? sourceName(i.source) : `${i.company.name}’s site`} ↗`} style={{ flexGrow: 1 }} onPress={openListing} />
            </Row>
          </>
        ) : (
          <>
            {canApply && (
              <Field label="Cover note (optional)" hint={`${note.length}/1000`} multiline maxLength={1000} value={note} onChangeText={setNote}
                editable={!busy} style={{ minHeight: 112, textAlignVertical: 'top' }} />
            )}
            <Row>
              {saveButton}
              <Button title={busy ? 'Applying…' : 'Apply'} disabled={!canApply} busy={busy} style={{ flexGrow: 1 }} onPress={apply} />
            </Row>
          </>
        )}
      </Card>
    </Screen>
  )
}
