/** Search with filters (FR-S-11). Internships the student is not eligible for are shown and labelled (OI-1). */
import { useLocalSearchParams } from 'expo-router'
import { useEffect, useState } from 'react'
import { View } from 'react-native'

import { ListingCard } from '../../components/internships'
import Select from '../../components/Select'
import SkillSearch from '../../components/SkillSearch'
import { Button, Card, Chip, ErrorAlert, Field, LoadError, Message, PageTitle, Placeholder, Row, Screen, Txt } from '../../components/ui'
import { useMetaOptions } from '../../hooks/useMetaOptions'
import { usePagedApi } from '../../hooks/usePagedApi'
import { useReloadOnFocus } from '../../hooks/useReloadOnFocus'
import { label, months } from '../../utils/format'
import { setSaved } from '../../utils/internships'

const NOT_IN_PANEL = ['q', 'sort'] // these two have their own controls on the page
const SORTS = [{ value: 'newest', label: 'Newest' }, { value: 'deadline', label: 'Deadline soonest' }, { value: 'stipend', label: 'Highest stipend' }]
const DURATIONS = [1, 2, 3, 4, 6, 9, 12].map((m) => ({ value: m, label: months(m) }))
/** Set or (with an empty value) remove filters. */
const patched = (filters, patch) =>
  Object.fromEntries(Object.entries({ ...filters, ...patch }).filter(([, v]) => v !== '' && v != null && v !== false))

const named = (items) => items.map((x) => ({ value: x.id, label: x.name }))

export default function Search() {
  const options = useMetaOptions()
  const [filters, setFilters] = useState({})
  const [draft, setDraft] = useState('')
  const [stipend, setStipend] = useState('')
  const [skill, setSkill] = useState(null)
  const [open, setOpen] = useState(false)
  const [actionError, setActionError] = useState(null)
  const { data, error, loading, reload, setData, hasMore, loadMore, loadingMore, moreError } = usePagedApi('/internships', filters, 10)
  useReloadOnFocus(reload)

  const update = (patch) => setFilters((f) => patched(f, patch))
  const active = Object.keys(filters).filter((k) => !NOT_IN_PANEL.includes(k)).length

  // The number pad can be left without the field ever ending its editing, so a pause in typing applies the stipend too.
  useEffect(() => {
    const timer = setTimeout(() => setFilters((f) => patched(f, { min_stipend: stipend })), 700)
    return () => clearTimeout(timer)
  }, [stipend])

  function clear() {
    setDraft('')
    setStipend('')
    setSkill(null)
    setFilters({})
  }

  // "Browse by field" on Home opens this tab with a category; `at` tells a new tap from the last one.
  const { category, at } = useLocalSearchParams()
  const [opened, setOpened] = useState(null)
  if (at && at !== opened) {
    setOpened(at)
    clear()
    setFilters({ category_id: Number(category) })
  }

  async function onToggleSave(listing) {
    setActionError(null)
    try {
      await setSaved(listing.id, !listing.saved, 'search')
      setData((d) => ({ ...d, items: d.items.map((x) => (x.id === listing.id ? { ...x, saved: !listing.saved } : x)) }))
    } catch (err) {
      setActionError(err)
    }
  }

  const opts = options.data
  const field = opts?.categories.find((x) => x.id === filters.category_id)?.name
  return (
    <Screen onRefresh={reload} refreshing={Boolean(data) && loading}>
      <PageTitle title="Search" region />
      <Field label="Search title, description or company" value={draft} onChangeText={setDraft} maxLength={100} returnKeyType="search"
        onSubmitEditing={() => update({ q: draft.trim() })} />
      <Row style={{ flexWrap: 'nowrap' }}>
        <Button title="Search" style={{ flex: 1 }} onPress={() => update({ q: draft.trim() })} />
        <Button kind="secondary" title={`Filters${active > 0 ? ` (${active})` : ''} ${open ? '▴' : '▾'}`} accessibilityLabel={`Filters, ${active} active`}
          style={{ flex: 1 }} aria-expanded={open} onPress={() => setOpen(!open)} />
      </Row>

      {open && (
        <Card>
          {options.error && <><ErrorAlert error={options.error} /><Button kind="link" title="Load the filters again" onPress={options.reload} /></>}
          {opts && (
            <>
              <Select label="Category" value={filters.category_id} options={named(opts.categories)} onChange={(v) => update({ category_id: v })} />
              <Select label="City" value={filters.city_id} options={named(opts.cities)} onChange={(v) => update({ city_id: v })} />
              {filters.city_id && (
                <Txt size="small" colour="muted">
                  Leaves out internships with no city listed, such as some remote ones. One in several cities is found only under the first.
                </Txt>
              )}
              <Select label="Work mode" value={filters.work_mode} options={opts.work_modes.map((m) => ({ value: m, label: label(m) }))} onChange={(v) => update({ work_mode: v })} />
            </>
          )}
          <Field label="Stipend at least (₹)" keyboardType="number-pad" maxLength={7} value={stipend} onChangeText={(t) => setStipend(t.replace(/\D/g, ''))}
            onEndEditing={() => update({ min_stipend: stipend })} />
          <Select label="Duration at most" value={filters.max_duration} options={DURATIONS} onChange={(v) => update({ max_duration: v })} />
          <Txt size="small" colour="muted">We don’t have stipend or duration for imported postings, so these two filters always include them.</Txt>
          {skill ? (
            <View style={{ gap: 8 }}>
              <Txt size="small" bold>Requires skill</Txt>
              <Row><Chip selected text={skill.name} accessibilityLabel={`Remove ${skill.name}`} onPress={() => { setSkill(null); update({ skill_id: null }) }} /></Row>
            </View>
          ) : (
            <SkillSearch label="Requires skill" onAdd={(s) => { setSkill(s); update({ skill_id: s.id }) }} />
          )}
          <Chip text="Only internships I'm eligible for" selected={filters.eligible_only} onPress={() => update({ eligible_only: !filters.eligible_only })} />
          <Button kind="secondary" title="Clear filters" onPress={clear} />
        </Card>
      )}

      <Select label="Sort" empty={null} options={SORTS} value={filters.sort || 'newest'} onChange={(v) => update({ sort: v })} />
      <ErrorAlert error={actionError} />
      {data && <ErrorAlert error={error} />}
      {!data && (error ? <LoadError error={error} onRetry={reload} /> : <Placeholder />)}
      {data && (
        <>
          <Txt size="small" colour="muted" accessibilityLiveRegion="polite">{`${data.total} result${data.total === 1 ? '' : 's'}${field ? ` in ${field}` : ''}`}</Txt>
          {data.items.length === 0 && <Message title="No internships match these filters" message="Try removing a filter or searching for something broader." />}
          {data.items.map((l) => <ListingCard key={l.id} listing={l} source="search" onToggleSave={onToggleSave} />)}
          <ErrorAlert error={moreError} />
          {hasMore && <Button kind="secondary" title={loadingMore ? 'Loading…' : 'Load more'} busy={loadingMore} disabled={loading} onPress={loadMore} />}
        </>
      )}
    </Screen>
  )
}
