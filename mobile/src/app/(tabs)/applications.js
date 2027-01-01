/** My applications: status, history, and withdraw before shortlisting (FR-S-15, OI-4). */
import { router } from 'expo-router'
import { useRef, useState } from 'react'
import { Alert as Dialog, View } from 'react-native'

import api from '../../api/client'
import FieldArt from '../../components/FieldArt'
import { openInternship } from '../../components/internships'
import { animateLayout } from '../../components/motion'
import Select from '../../components/Select'
import { Button, Card, Chip, ErrorAlert, LoadError, Loading, Message, PageTitle, Row, Screen, Txt } from '../../components/ui'
import { usePagedApi } from '../../hooks/usePagedApi'
import { useReloadOnFocus } from '../../hooks/useReloadOnFocus'
import { formatDate, label } from '../../utils/format'

const STATUSES = ['applied', 'under_review', 'shortlisted', 'selected', 'rejected', 'withdrawn']
const WITHDRAWABLE = ['applied', 'under_review'] // OI-4: only before shortlisting
const TONES = { applied: 'sky', under_review: 'tint', shortlisted: 'violet', selected: 'have', rejected: 'danger' }

export default function Applications() {
  const [status, setStatus] = useState(null)
  const [openId, setOpenId] = useState(null) // application whose history is shown
  const [busyId, setBusyId] = useState(null)
  const [actionError, setActionError] = useState(null)
  const acting = useRef(false)
  const { data, error, loading, reload, setData, hasMore, loadMore, loadingMore, moreError } =
    usePagedApi('/students/me/applications', status ? { status } : {}, 20)
  useReloadOnFocus(reload)

  async function withdraw(app) {
    if (acting.current) return
    acting.current = true
    setBusyId(app.id)
    setActionError(null)
    try {
      const { data: updated } = await api.post(`/applications/${app.id}/withdraw`)
      setData((d) => ({ ...d, items: d.items.map((a) => (a.id === updated.id ? updated : a)) }))
    } catch (err) {
      setActionError(err)
    } finally {
      acting.current = false
      setBusyId(null)
    }
  }

  const confirmWithdraw = (app) => Dialog.alert('Withdraw this application?',
    `You are withdrawing from ${app.internship.title}. You won't be able to apply to it again.`,
    [{ text: 'Keep application', style: 'cancel' }, { text: 'Withdraw', style: 'destructive', onPress: () => withdraw(app) }])

  if (!data) return error ? <LoadError error={error} onRetry={reload} /> : <Loading />

  return (
    <Screen onRefresh={reload} refreshing={loading}>
      <PageTitle title="Applications" />
      <Select label="Status" empty="All statuses" value={status} options={STATUSES.map((s) => ({ value: s, label: label(s) }))} onChange={setStatus} />
      <ErrorAlert error={actionError || error} />
      {data.items.length === 0 && (
        <Message title={status ? 'No applications with this status' : 'No applications yet'}
          action={!status && <Button title="Find internships" onPress={() => router.navigate('/matches')} />} />
      )}
      {data.items.map((a) => (
        <Card key={a.id}>
          <View style={{ flexDirection: 'row', gap: 16 }}>
            <FieldArt name={a.internship.category?.name} width={48} height={48} />
            <View style={{ flex: 1, gap: 4 }}>
              <Txt size="heading">{a.internship.title}</Txt>
              <Txt>{a.internship.company.name}</Txt>
            </View>
          </View>
          <Row><Chip text={label(a.status)} tone={TONES[a.status]} /><Txt size="small" colour="muted">Applied {formatDate(a.applied_at)}</Txt></Row>
          {openId === a.id && (
            <View accessibilityLabel={`Status history for ${a.internship.title}`} style={{ gap: 4 }}>
              {a.history.map((h, n) => (
                <Txt key={n} size="small">{n > 0 ? '→ ' : ''}{label(h.to_status)} · {formatDate(h.changed_at)}{h.note ? ` — “${h.note}”` : ''}</Txt>
              ))}
            </View>
          )}
          <Row>
            <Button kind="secondary" title="View" accessibilityLabel={`View ${a.internship.title}`} onPress={() => openInternship(a.internship.id, 'direct')} />
            <Button kind="link" title={openId === a.id ? 'Hide history' : 'History'} accessibilityLabel={`History of ${a.internship.title}`} aria-expanded={openId === a.id}
              onPress={() => { animateLayout(); setOpenId(openId === a.id ? null : a.id) }} />
            {WITHDRAWABLE.includes(a.status) && (
              <Button kind="link" title="Withdraw" accessibilityLabel={`Withdraw from ${a.internship.title}`} busy={busyId === a.id} onPress={() => confirmWithdraw(a)} />
            )}
          </Row>
        </Card>
      ))}
      <ErrorAlert error={moreError} />
      {hasMore && <Button kind="secondary" title={loadingMore ? 'Loading…' : 'Load more'} busy={loadingMore} disabled={loading} onPress={loadMore} />}
    </Screen>
  )
}
