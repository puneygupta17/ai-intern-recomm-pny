/**
 * One internship: details, eligibility, skill gap, score breakdown and apply (FR-S-09, FR-S-14).
 * Save and Apply stay at the bottom of the screen. Apply opens a sheet first, because an application cannot be repeated.
 */
import { router, useLocalSearchParams } from 'expo-router'
import * as WebBrowser from 'expo-web-browser'
import { useEffect, useRef, useState } from 'react'
import { ScrollView, View } from 'react-native'

import api from '../../api/client'
import FieldArt from '../../components/FieldArt'
import { Meta, SaveButton, ScoreBar, Skills, StipendFact } from '../../components/internships'
import { Pulse } from '../../components/motion'
import Sheet from '../../components/Sheet'
import { Alert, Button, Card, ErrorAlert, Field, IconTile, LoadError, Loading, Message, Screen, Txt } from '../../components/ui'
import { refused as refusedTouch, success } from '../../haptics'
import { useApi } from '../../hooks/useApi'
import { useReloadOnFocus } from '../../hooks/useReloadOnFocus'
import { addRecent, removeRecent } from '../../recent'
import { descriptionParts } from '../../utils/description'
import { formatDate, listedLocation } from '../../utils/format'
import { SOURCES } from '../../utils/internships'
import { saveNow } from '../../utils/saveNow'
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
  const [writing, setWriting] = useState(false) // the sheet with the cover note is open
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

  const gone = error?.status === 404
  const opened = i?.id
  useEffect(() => {
    if (gone) removeRecent(Number(id))
    else if (opened) addRecent(i)
    // Once per internship, not after every reload
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [gone, opened])

  if (gone) return <Message title="Internship not found" message="It may have been removed or is not published." />
  if (!i) return error ? <LoadError error={error} onRetry={reload} /> : <Loading />

  const e = i.explanation
  const score = e && Object.values(e.contributions).reduce((a, b) => a + b, 0)
  const imported = isImported(i.source)
  const onBoard = Boolean(boardUrl(i.source)) // listed on a separate job board, not on the company's own site
  // An imported posting with no rules does not mean "open to all": the source board just doesn't list them.
  const unlisted = imported && !i.eligible_degrees.length && !i.eligible_branches.length && !i.eligible_years.length && i.min_cgpa == null
  const canApply = i.eligibility.eligible && !i.applied && refused !== i

  async function toggleSave() {
    setActionError(null)
    try {
      await saveNow(i, source, (saved) => setData((d) => ({ ...d, saved })))
    } catch (err) {
      setActionError(err)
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
      success()
      setApplied(true)
      setWriting(false)
    } catch (err) {
      refusedTouch()
      setActionError(err)
      // Refused, not merely unsent: stop offering Apply and ask what has changed.
      if ([403, 404, 409].includes(err.status)) {
        setRefused(i)
        setWriting(false) // the reason is shown above the buttons
        reload()
      }
    } finally {
      sending.current = false
      setBusy(false)
    }
  }

  const openListing = () => WebBrowser.openBrowserAsync(i.external_url).catch(() =>
    setActionError({ message: 'Could not open the browser on this phone.' }))

  const main = { style: { flex: 1 } }
  const footer = (
    <>
      {applied && (
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 16 }}>
          <Pulse on atStart><IconTile icon="check" tone="have" /></Pulse>
          <Txt bold accessibilityLiveRegion="polite" style={{ flex: 1 }}>Application sent</Txt>
        </View>
      )}
      {!writing && <ErrorAlert error={actionError} />}
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
        <SaveButton saved={i.saved} title="this internship" onPress={toggleSave} />
        {imported ? <Button {...main} title={`Apply on ${onBoard ? sourceName(i.source) : `${i.company.name}’s site`} ↗`} onPress={openListing} />
          : i.applied ? <Button {...main} title="Track your application" onPress={() => router.navigate('/applications')} />
            : <Button {...main} title="Apply" disabled={!canApply} onPress={() => { setActionError(null); setWriting(true) }} />}
      </View>
    </>
  )

  return (
    <Screen onRefresh={reload} refreshing={loading} footer={footer}>
      <FieldArt name={i.category.name} width={64} height={64} radius={16} />
      <View style={{ gap: 8 }}>
        <Txt size="title">{i.title}</Txt>
        <Txt bold>{i.company.name} · {i.category.name}</Txt>
        <StipendFact internship={i} />
        <Meta internship={i} stipend={false} />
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
        <Alert>✓ You have applied.</Alert>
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
        <Txt selectable>
          {descriptionParts(i.description).map((p, n) => (p.heading ? <Txt key={n} style={{ fontWeight: '700' }}>{p.text}</Txt> : p.text))}
        </Txt>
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

      {imported && (
        <Card title="How to apply">
          <Txt size="small">
            {onBoard
              ? `This internship by ${i.company.name} is listed on ${sourceName(i.source)}, a remote-job board, so you apply there.`
              : `This internship is listed from ${i.company.name}’s own careers site, so you apply there.`}
            {' '}Matching and the skill gap above still apply.
          </Txt>
        </Card>
      )}

      <Sheet open={writing} title={`Apply to ${i.company.name}`} locked={busy} onClose={() => setWriting(false)}>
        <ScrollView keyboardShouldPersistTaps="handled" style={{ flexGrow: 0 }} contentContainerStyle={{ padding: 16, gap: 16 }}>
          <Txt bold>{i.title}</Txt>
          <Field label="Cover note (optional)" hint={`${note.length}/1000`} multiline maxLength={1000} value={note} onChangeText={setNote}
            editable={!busy} style={{ minHeight: 112, maxHeight: 200, textAlignVertical: 'top' }} />
          <Txt size="small" colour="muted">You can apply to an internship once, even if you withdraw later.</Txt>
          <ErrorAlert error={actionError} />
          <Button title={busy ? 'Sending…' : 'Send application'} disabled={!canApply} busy={busy} onPress={apply} />
        </ScrollView>
      </Sheet>
    </Screen>
  )
}
