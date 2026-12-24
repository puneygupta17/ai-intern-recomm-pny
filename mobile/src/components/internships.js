/** Cards and details shared by the internship screens. The server decides scores and eligibility; this only shows them. */
import { router } from 'expo-router'
import { Linking, View } from 'react-native'

import { SCORE_COLOURS, useTheme } from '../theme'
import { formatDate, label, location, money, months } from '../utils/format'
import { boardUrl, isImported, sourceName } from '../utils/sources'
import { Button, Card, Chip, Row, Txt } from './ui'

export const openInternship = (id, source) => router.push({ pathname: '/internship/[id]', params: { id, source } })

export function Meta({ internship: i }) {
  const board = boardUrl(i.source)
  // We have no real stipend, duration or deadline for imported postings, so those parts are left out.
  const parts = isImported(i.source)
    ? [location(i), !board && 'Listed on the company’s site']
    : [location(i), i.stipend_monthly != null && `${money(i.stipend_monthly)}/month`, i.duration_months != null && months(i.duration_months),
      i.deadline && `Apply by ${formatDate(i.deadline)}`]
  return (
    <Txt size="small" colour="muted">
      {parts.filter(Boolean).join(' · ')}
      {board && <> · via <Txt size="small" colour="link" accessibilityRole="link" onPress={() => Linking.openURL(board)}>{sourceName(i.source)}</Txt></>}
    </Txt>
  )
}

export function Skills({ title, skills, tone }) {
  if (!skills?.length) return null
  return (
    <View style={{ gap: 6 }}>
      {title && <Txt size="tiny" bold colour="muted">{title}</Txt>}
      <Row>{skills.map((s) => <Chip key={s.id} text={s.name} tone={tone} />)}</Row>
    </View>
  )
}

const ORDER = ['skill', 'semantic', 'preference', 'collaborative']
/** One bar segment per component, sized by its contribution. The contributions add up to the score (FR-E-04). */
export function ScoreBar({ contributions, numbers = false }) {
  const { c } = useTheme()
  const parts = ORDER.filter((k) => (contributions?.[k] || 0) > 0)
  const text = parts.map((k) => `${label(k)} ${Math.round(contributions[k] * 100)} points`).join(', ')
  return (
    <View accessible accessibilityLabel={`Score made of: ${text || 'no matching signals'}`} style={{ gap: 6 }}>
      <View style={{ height: 8, borderRadius: 4, overflow: 'hidden', flexDirection: 'row', backgroundColor: c.track }}>
        {parts.map((k) => <View key={k} style={{ width: `${contributions[k] * 100}%`, backgroundColor: SCORE_COLOURS[k] }} />)}
      </View>
      <Row style={{ columnGap: 14, rowGap: 2 }}>
        {parts.map((k) => (
          <Row key={k} style={{ gap: 5 }}>
            <View style={{ width: 8, height: 8, borderRadius: 4, backgroundColor: SCORE_COLOURS[k] }} />
            <Txt size="tiny" colour="muted">{label(k)}{numbers ? ` ${contributions[k].toFixed(2)}` : ''}</Txt>
          </Row>
        ))}
      </Row>
    </View>
  )
}

const saveTitle = (saved) => (saved ? '★ Saved' : '☆ Save')

export function RecommendationCard({ item, busy, onToggleSave, onDismiss }) {
  const { internship: i, explanation: e } = item
  return (
    <Card>
      <Txt size="heading">{i.title}</Txt>
      <Row><Txt bold size="small">{i.company.name}</Txt><Chip tone="tint" text={`${item.score_percent}% match`} /></Row>
      <Meta internship={i} />
      {e.reasons.length > 0 && (
        <View><Txt size="small" bold>Why this fits</Txt>{e.reasons.map((r) => <Txt key={r.component} size="small">• {r.text}</Txt>)}</View>
      )}
      {e.matched_preferences?.length > 0 && <Row>{e.matched_preferences.map((p) => <Chip key={p.type} tone="tint" text={`✓ ${p.text}`} />)}</Row>}
      <Skills title="You have" skills={e.matched_skills} tone="have" />
      <Skills title="Missing" skills={e.missing_skills} tone="missing" />
      <ScoreBar contributions={e.contributions} />
      <Button title="View and apply" onPress={() => openInternship(i.id, 'recommendation')} accessibilityLabel={`View and apply: ${i.title}`} />
      <Row>
        <Button kind="secondary" title={saveTitle(item.saved)} disabled={busy} style={{ flex: 1 }} onPress={() => onToggleSave(item)} accessibilityLabel={`${item.saved ? 'Unsave' : 'Save'} ${i.title}`} />
        <Button kind="secondary" title="Not interested" disabled={busy} style={{ flex: 1 }} onPress={() => onDismiss(item)} accessibilityLabel={`Not interested in ${i.title}`} />
      </Row>
    </Card>
  )
}

export function ListingCard({ listing: l, source, onToggleSave }) {
  return (
    <Card>
      <Txt size="heading">{l.title}</Txt>
      <Txt size="small">{l.company.name} · {l.category.name}</Txt>
      <Meta internship={l} />
      <Skills skills={l.required_skills} />
      {l.applied && <Txt size="small" colour="onSuccess">✓ You have applied</Txt>}
      {!l.eligibility.eligible && !l.applied && <Txt size="small" colour="onWarning">⚠ Not eligible: {l.eligibility.reasons.map((r) => r.message).join(' ')}</Txt>}
      <Row>
        <Button kind="secondary" title={saveTitle(l.saved)} style={{ flex: 1 }} onPress={() => onToggleSave(l)} accessibilityLabel={`${l.saved ? 'Unsave' : 'Save'} ${l.title}`} />
        <Button title="View" style={{ flex: 1 }} onPress={() => openInternship(l.id, source)} accessibilityLabel={`View ${l.title}`} />
      </Row>
    </Card>
  )
}
