/** For you: recommendations with reasons, save, and "Not interested" with undo (FR-S-08, FR-S-13, FR-E-10). */
import { router } from 'expo-router'
import { useContext, useRef, useState } from 'react'
import { View } from 'react-native'

import api from '../../api/client'
import { RecommendationCard } from '../../components/internships'
import { Roll } from '../../components/motion'
import { Alert, Button, ErrorAlert, LoadError, Loading, FrameInsets, Message, PageTitle, Screen, Txt } from '../../components/ui'
import { useApi } from '../../hooks/useApi'
import { useReloadOnFocus } from '../../hooks/useReloadOnFocus'
import { useTheme } from '../../theme'
import { saveNow } from '../../utils/saveNow'

export default function Matches() {
  const { c } = useTheme()
  const { bottom } = useContext(FrameInsets)
  const { data, error, loading, reload, setData } = useApi(
    (signal) => api.get('/students/me/recommendations', { signal }).then((r) => r.data), [])
  useReloadOnFocus(reload)
  const acting = useRef(false)
  const [busyId, setBusyId] = useState(null)
  const [actionError, setActionError] = useState(null)
  const [dismissed, setDismissed] = useState(null) // { item, index } of the last "Not interested", for Undo

  async function act(item, action) {
    if (acting.current) return
    acting.current = true
    setBusyId(item.internship.id)
    setActionError(null)
    try {
      await action()
    } catch (err) {
      setActionError(err)
    } finally {
      acting.current = false
      setBusyId(null)
    }
  }

  const sameAs = (item) => (x) => x.internship.id === item.internship.id

  async function onToggleSave(item) {
    setActionError(null)
    try {
      await saveNow({ id: item.internship.id, saved: item.saved }, 'recommendation', (saved) =>
        setData((d) => ({ ...d, items: d.items.map((x) => (sameAs(item)(x) ? { ...x, saved } : x)) })))
    } catch (err) {
      setActionError(err)
    }
  }

  const onDismiss = (item) => act(item, async () => {
    await api.post(`/internships/${item.internship.id}/dismiss`, {}, { params: { source: 'recommendation' } })
    setDismissed({ item, index: data.items.findIndex(sameAs(item)) })
    setData((d) => ({ ...d, items: d.items.filter((x) => !sameAs(item)(x)) }))
  })

  const onUndo = () => act(dismissed.item, async () => {
    const { item, index } = dismissed
    await api.delete(`/internships/${item.internship.id}/dismiss`)
    setData((d) => {
      const rest = d.items.filter((x) => !sameAs(item)(x))
      return { ...d, items: [...rest.slice(0, index), item, ...rest.slice(index)] }
    })
    setDismissed(null)
  })

  if (!data) {
    return error ? <LoadError title="Couldn't load recommendations." error={error} onRetry={reload} /> : <Loading label="Finding your best matches…" />
  }

  const empty = data.reason === 'PROFILE_INCOMPLETE' ? (
    <Message title="Complete your profile to get recommendations" message="Add at least a few skills or interests so we can match you."
      action={<Button title="Go to profile" onPress={() => router.navigate('/profile')} />} />
  ) : (
    <Message title="No open internships match your eligibility right now"
      message="Check back later, or search all internships, including ones you're not yet eligible for."
      action={<Button title="Search internships" onPress={() => router.navigate('/search')} />} />
  )

  return (
    <View style={{ flex: 1 }}>
      <Screen onRefresh={reload} refreshing={loading}>
        <PageTitle title="For you" note={<Roll value={data.items.length}>{(n) => <Txt colour="muted">{`${n} recommended`}</Txt>}</Roll>} region />
        <ErrorAlert error={error} />
        {data.cold_start && data.items.length > 0 && (
          <Alert>
            New here? These matches are based on your profile. Once you have viewed, saved or applied to five internships, what similar students engaged with is used too.
          </Alert>
        )}
        {data.items.length === 0 ? empty : data.items.map((item, n) => (
          <RecommendationCard key={item.internship.id} item={item} best={n === 0} busy={busyId === item.internship.id} onToggleSave={onToggleSave} onDismiss={onDismiss} />
        ))}
      </Screen>
      {(actionError || dismissed) && (
        // Floats over the list, so it is visible wherever the tapped card was
        <View style={{ position: 'absolute', left: 16, right: 16, bottom: bottom + 8, padding: 8, paddingLeft: 16, gap: 8, borderRadius: 24, boxShadow: c.shadow, backgroundColor: c.surface }}>
          <ErrorAlert error={actionError} />
          {dismissed && (
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
              <Txt size="small" accessibilityLiveRegion="polite" style={{ flex: 1 }}>Removed “{dismissed.item.internship.title}”.</Txt>
              <Button kind="link" title="Undo" disabled={busyId != null} onPress={onUndo} />
              <Button kind="link" title="Close" onPress={() => setDismissed(null)} />
            </View>
          )}
        </View>
      )}
    </View>
  )
}
