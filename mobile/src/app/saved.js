/** Saved internships, newest first; closed postings stay listed with their reason (FR-S-12). */
import { router } from 'expo-router'
import { useState } from 'react'

import { ListingCard } from '../components/internships'
import { Button, ErrorAlert, LoadError, Loading, Message, Screen } from '../components/ui'
import { usePagedApi } from '../hooks/usePagedApi'
import { useReloadOnFocus } from '../hooks/useReloadOnFocus'
import { setSaved } from '../utils/internships'

export default function Saved() {
  const [actionError, setActionError] = useState(null)
  const { data, error, loading, reload, setData, hasMore, loadMore, loadingMore, moreError } = usePagedApi('/students/me/saved', {}, 10)
  useReloadOnFocus(reload)

  async function onToggleSave(listing) {
    setActionError(null)
    try {
      await setSaved(listing.id, false, 'saved')
      setData((d) => ({ ...d, total: d.total - 1, items: d.items.filter((x) => x.id !== listing.id) }))
      reload() // fills the gap from the next page
    } catch (err) {
      setActionError(err)
    }
  }

  if (!data) return error ? <LoadError error={error} onRetry={reload} /> : <Loading />

  return (
    <Screen onRefresh={reload} refreshing={loading}>
      <ErrorAlert error={actionError || error} />
      {data.items.length === 0 && (
        <Message title="Nothing saved yet" message="Save internships from your recommendations or search results to compare them later."
          action={<Button title="See recommendations" onPress={() => router.navigate('/matches')} />} />
      )}
      {data.items.map((l) => <ListingCard key={l.id} listing={l} source="saved" onToggleSave={onToggleSave} />)}
      <ErrorAlert error={moreError} />
      {hasMore && <Button kind="secondary" title={loadingMore ? 'Loading…' : 'Load more'} busy={loadingMore} disabled={loading} onPress={loadMore} />}
    </Screen>
  )
}
