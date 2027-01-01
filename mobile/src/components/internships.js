/** Cards and details shared by the internship screens. The server decides scores and eligibility; this only shows them. */
import { router } from 'expo-router'
import { useState } from 'react'
import { Linking, View } from 'react-native'

import { tick } from '../haptics'
import { useTheme } from '../theme'
import { formatDate, label, location, money, months } from '../utils/format'
import { boardUrl, isImported, sourceName } from '../utils/sources'
import FieldArt from './FieldArt'
import { animateLayout, Reveal } from './motion'
import { Button, Card, Chip, IconButton, Row, Txt } from './ui'

export const openInternship = (id, source) => router.push({ pathname: '/internship/[id]', params: { id, source } })

const perMonth = (amount) => (amount === 0 ? 'Unpaid' : `${money(amount)}/month`)

/** One line under a title. The stipend comes first and stands out; the page that shows it above turns it off here. */
export function Meta({ internship: i, stipend: withStipend = true }) {
  const board = boardUrl(i.source)
  // We have no real stipend, duration or deadline for imported postings, so those parts are left out.
  const parts = isImported(i.source)
    ? [location(i), !board && 'Listed on the company’s site']
    : [location(i), i.duration_months != null && months(i.duration_months),
      i.deadline && `Apply by ${formatDate(i.deadline)}`]
  const stipend = withStipend && !isImported(i.source) && i.stipend_monthly != null && perMonth(i.stipend_monthly)
  return (
    <Txt size="small" colour="muted">
      {stipend && <><Txt size="small" bold>{stipend}</Txt> · </>}
      {parts.filter(Boolean).join(' · ')}
      {board && <> · via <Txt size="small" colour="link" accessibilityRole="link" onPress={() => Linking.openURL(board)}>{sourceName(i.source)}</Txt></>}
    </Txt>
  )
}

/** The stipend with its total, before anything else about the posting. An imported one says that it is not listed. */
export function StipendFact({ internship: i }) {
  if (isImported(i.source) || i.stipend_monthly == null) return <Txt size="small" colour="muted">Stipend not listed</Txt>
  const total = i.stipend_monthly > 0 && i.duration_months > 1
  return (
    <View>
      <Txt size="heading" accessibilityRole="text">{perMonth(i.stipend_monthly)}</Txt>
      {total && <Txt size="small" colour="muted">{money(i.stipend_monthly * i.duration_months)} in total for {months(i.duration_months)}</Txt>}
    </View>
  )
}

const MARK = { have: '✓ ', missing: '✗ ' } // so that the meaning is not in the colour alone (NFR-16)
export function Skills({ title, skills, tone }) {
  if (!skills?.length) return null
  return (
    <View style={{ gap: 8 }}>
      {title && <Txt size="small" bold colour="muted">{title}</Txt>}
      <Row>{skills.map((s) => <Chip key={s.id} text={`${MARK[tone] ?? ''}${s.name}`} tone={tone} />)}</Row>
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
    <View accessible accessibilityLabel={`Score made of: ${text || 'no matching signals'}`} style={{ gap: 8 }}>
      <View style={{ borderRadius: 4, overflow: 'hidden', backgroundColor: c.track }}>
        <Reveal>
          <View style={{ height: 8, flexDirection: 'row' }}>
            {parts.map((k) => <View key={k} style={{ width: `${contributions[k] * 100}%`, backgroundColor: c.score[k] }} />)}
          </View>
        </Reveal>
      </View>
      <Row style={{ columnGap: 16, rowGap: 4 }}>
        {parts.map((k) => (
          <Row key={k} style={{ gap: 4 }}>
            <View style={{ width: 8, height: 8, borderRadius: 4, backgroundColor: c.score[k] }} />
            <Txt size="small" colour="muted">{label(k)}{numbers ? ` ${contributions[k].toFixed(2)}` : ''}</Txt>
          </Row>
        ))}
      </Row>
    </View>
  )
}

/** The match score, the first thing to read on a card. */
export const Score = ({ percent, size = 'heading' }) => (
  <View accessible accessibilityLabel={`${percent}% match`} style={{ alignItems: 'flex-end' }}>
    <Txt size={size} colour="link" accessibilityRole="text">{percent}%</Txt>
    <Txt size="small" colour="muted">match</Txt>
  </View>
)

export const SaveButton = ({ saved, title, onPress }) =>
  <IconButton icon="bookmark" on={Boolean(saved)} text={saved ? 'Saved' : 'Save'} label={saved ? `Saved. Unsave ${title}` : `Save ${title}`} onPress={() => { tick(); onPress() }} />

/**
 * `best` marks the top match: a larger score, the only filled button of the list, and its details open from the start.
 * Other cards show the strongest reason; the same card grows to show the rest.
 */
export function RecommendationCard({ item, best = false, busy, onToggleSave, onDismiss }) {
  const { internship: i, explanation: e } = item
  const [open, setOpen] = useState(best)
  const reasons = open ? e.reasons : e.reasons.slice(0, 1)
  return (
    <Card>
      <View style={{ flexDirection: 'row', gap: 16 }}>
        <FieldArt name={i.category?.name} width={48} height={48} />
        <View style={{ flex: 1, gap: 4 }}>
          {best && <Txt size="small" bold colour="link">Best match</Txt>}
          <Txt size="heading">{i.title}</Txt>
          <Txt>{i.company.name}</Txt>
        </View>
        <Score percent={item.score_percent} size={best ? 'title' : 'heading'} />
      </View>
      <Meta internship={i} />
      {reasons.length > 0 && (
        <View style={{ gap: 4 }}><Txt size="small" bold>Why this fits</Txt>{reasons.map((r) => <Txt key={r.component} size="small">• {r.text}</Txt>)}</View>
      )}
      {open && e.matched_preferences?.length > 0 && <Row>{e.matched_preferences.map((p) => <Chip key={p.type} tone="tint" text={`✓ ${p.text}`} />)}</Row>}
      {open && <Skills title="You have" skills={e.matched_skills} tone="have" />}
      {open && <Skills title="Missing" skills={e.missing_skills} tone="missing" />}
      <ScoreBar contributions={e.contributions} />
      <Button kind="link" title={open ? 'Show less ▴' : 'Skills and reasons ▾'} accessibilityLabel={`${open ? 'Show less' : 'Skills and reasons'}: ${i.title}`} aria-expanded={open}
        style={{ alignSelf: 'flex-start', marginHorizontal: -8, marginVertical: -8 }} onPress={() => { animateLayout(); setOpen(!open) }} />
      <Row style={{ flexWrap: 'nowrap' }}>
        <Button kind={best ? 'primary' : 'secondary'} title="View and apply" style={{ flex: 1 }} onPress={() => openInternship(i.id, 'recommendation')} accessibilityLabel={`View and apply: ${i.title}`} />
        <SaveButton saved={item.saved} title={i.title} onPress={() => onToggleSave(item)} />
        <IconButton icon="close" text="Hide" label={`Hide ${i.title}, not interested`} disabled={busy} onPress={() => onDismiss(item)} />
      </Row>
    </Card>
  )
}

export function ListingCard({ listing: l, source, onToggleSave }) {
  return (
    <Card>
      <View style={{ flexDirection: 'row', gap: 16 }}>
        <FieldArt name={l.category.name} width={48} height={48} />
        <View style={{ flex: 1, gap: 4 }}>
          <Txt size="heading">{l.title}</Txt>
          <Txt>{l.company.name}</Txt>
          <Txt size="small" colour="muted">{l.category.name}</Txt>
        </View>
      </View>
      <Meta internship={l} />
      <Skills skills={l.required_skills} />
      {l.applied && <Txt size="small" colour="onSuccess">✓ You have applied</Txt>}
      {!l.eligibility.eligible && !l.applied && <Txt size="small" colour="onWarning">⚠ Not eligible: {l.eligibility.reasons.map((r) => r.message).join(' ')}</Txt>}
      <Row style={{ flexWrap: 'nowrap' }}>
        <Button kind="secondary" title="View" style={{ flex: 1 }} onPress={() => openInternship(l.id, source)} accessibilityLabel={`View ${l.title}`} />
        <SaveButton saved={l.saved} title={l.title} onPress={() => onToggleSave(l)} />
      </Row>
    </Card>
  )
}
