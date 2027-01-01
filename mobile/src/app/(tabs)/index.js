/** Home: the best match first (or, until there is one, the next step of the profile), then what is less urgent. */
import { router } from 'expo-router'
import { Pressable, ScrollView, View } from 'react-native'

import api from '../../api/client'
import FieldArt from '../../components/FieldArt'
import Logo from '../../components/Logo'
import { openInternship } from '../../components/internships'
import { Roll } from '../../components/motion'
import { Button, Card, ErrorAlert, LoadError, Loading, PageTitle, ProgressBar, Row, Screen, Txt } from '../../components/ui'
import { useAuth } from '../../context/AuthContext'
import { useApi } from '../../hooks/useApi'
import { useMetaOptions } from '../../hooks/useMetaOptions'
import { useReloadOnFocus } from '../../hooks/useReloadOnFocus'
import { useRecent } from '../../recent'
import { BAND } from '../../theme'
import { FIELDS } from '../../utils/fields'
import { label } from '../../utils/format'
import { completeness } from '../../utils/profile'

export default function Home() {
  const { user } = useAuth()
  const { data, error, loading, reload } = useApi(async (signal) => {
    const [profile, recs, gap, apps] = await Promise.all([
      api.get('/students/me/profile', { signal }),
      api.get('/students/me/recommendations', { params: { n: 3 }, signal }),
      api.get('/students/me/skill-gap', { params: { n: 10 }, signal }),
      api.get('/students/me/applications', { params: { size: 100 }, signal }),
    ])
    return { profile: profile.data, recs: recs.data, gap: gap.data, apps: apps.data }
  }, [])
  useReloadOnFocus(reload)
  const { data: options } = useMetaOptions()
  const recent = useRecent()

  if (!data) return error ? <LoadError error={error} onRetry={reload} /> : <Loading />

  const { percent, next } = completeness(data.profile)
  const incomplete = data.recs.reason === 'PROFILE_INCOMPLETE'
  const counts = {}
  data.apps.items.forEach((a) => (counts[a.status] = (counts[a.status] || 0) + 1))

  const [best, ...others] = data.recs.items
  const openMatch = (r) => openInternship(r.internship.id, 'recommendation')

  // The fields of the website's home page that exist as categories on the server
  const fields = FIELDS.map((f) => options?.categories.find((x) => x.name === f.name)).filter(Boolean)

  return (
    <Screen onRefresh={reload} refreshing={loading}>
      <Logo />
      <PageTitle title={`Welcome, ${user?.full_name.split(' ')[0]}`} />
      <ErrorAlert error={error} />

      {best && (
        <Card style={{ padding: 0, gap: 0, overflow: 'hidden' }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 16, paddingHorizontal: 24, paddingVertical: 16,
            experimental_backgroundImage: `linear-gradient(120deg, ${BAND[0]} 0%, ${BAND[1]} 60%, ${BAND[2]} 100%)` }}>
            <Txt size="heading" style={{ flex: 1, color: '#ffffff' }}>Your best match</Txt>
            <Txt size="title" accessibilityRole="text" accessibilityLabel={`${best.score_percent}% match`} style={{ color: '#ffffff' }}>{best.score_percent}%</Txt>
          </View>
          <View style={{ padding: 24, gap: 16 }}>
            <View style={{ flexDirection: 'row', gap: 16 }}>
              <FieldArt name={best.internship.category?.name} width={64} height={64} radius={16} />
              <View style={{ flex: 1, gap: 4 }}>
                <Txt size="heading">{best.internship.title}</Txt>
                <Txt>{best.internship.company.name}</Txt>
              </View>
            </View>
            {best.explanation?.reasons?.[0] && <Txt size="small" colour="muted">{best.explanation.reasons[0].text}</Txt>}
            <Button title="View internship" accessibilityLabel={`View ${best.internship.title}`} onPress={() => openMatch(best)} />
          </View>
        </Card>
      )}

      {next && (
        <Card title="Complete your profile" icon="user">
          <ProgressBar percent={percent} label="Profile completeness" />
          <Roll value={percent}>{(now) => <Txt size="small" colour="muted">{now}% complete</Txt>}</Roll>
          <Button kind={best ? 'secondary' : 'primary'} title={`Next: ${next}`} onPress={() => router.navigate('/profile')} />
        </Card>
      )}

      <Card title={best ? 'More matches' : 'Top matches'} icon="spark" tone="violet">
        {!best && (
          <Txt size="small" colour="muted">
            {incomplete ? 'Add skills or interests to your profile to get recommendations.' : 'No open internships match your eligibility right now.'}
          </Txt>
        )}
        {others.map((r) => (
          <Pressable key={r.internship.id} accessibilityRole="button" accessibilityLabel={`${r.internship.title}, ${r.internship.company.name}, ${r.score_percent}% match`}
            onPress={() => openMatch(r)}
            style={({ pressed }) => ({ minHeight: 48, flexDirection: 'row', alignItems: 'center', gap: 16, opacity: pressed ? 0.6 : 1 })}>
            <View style={{ flex: 1 }}>
              <Txt bold>{r.internship.title}</Txt>
              <Txt size="small" colour="muted">{r.internship.company.name}</Txt>
            </View>
            <Txt bold colour="link">{r.score_percent}%</Txt>
          </Pressable>
        ))}
        <Button kind="secondary" title="See all recommendations" onPress={() => router.navigate('/matches')} />
      </Card>

      {recent.length > 0 && (
        <View style={{ gap: 16 }}>
          <Txt size="heading">Recently viewed</Txt>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginHorizontal: -16 }} contentContainerStyle={{ paddingHorizontal: 16, gap: 16 }}>
            {recent.map((r) => (
              <Pressable key={r.id} accessibilityRole="button" accessibilityLabel={`${r.title}, ${r.company}, viewed recently`} onPress={() => openInternship(r.id, 'direct')}
                style={({ pressed }) => ({ width: 240, opacity: pressed ? 0.7 : 1 })}>
                <Card style={{ flex: 1, flexDirection: 'row', boxShadow: 'none' }}>
                  <FieldArt name={r.category} width={48} height={48} />
                  <View style={{ flex: 1 }}>
                    <Txt bold numberOfLines={2}>{r.title}</Txt>
                    <Txt size="small" colour="muted" numberOfLines={1}>{r.company}</Txt>
                  </View>
                </Card>
              </Pressable>
            ))}
          </ScrollView>
        </View>
      )}

      <Card title="Skills to learn next" icon="layers" tone="missing">
        {data.gap.skills.length === 0 ? (
          <Txt size="small" colour="muted">
            {data.gap.based_on > 0 ? 'No missing skills across your top matches.' : incomplete ? 'Add skills to see what to learn.' : 'No matches to compare yet.'}
          </Txt>
        ) : (
          <View style={{ gap: 8 }}>
            {data.gap.skills.slice(0, 5).map((g) => (
              <Row key={g.skill.id} style={{ justifyContent: 'space-between' }}>
                <Txt bold>{g.skill.name}</Txt>
                <Txt size="small" colour="muted">needed by {g.needed_by} of {data.gap.based_on}</Txt>
              </Row>
            ))}
          </View>
        )}
      </Card>

      {fields.length > 0 && (
        <View style={{ gap: 16 }}>
          <Txt size="heading">Browse by field</Txt>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginHorizontal: -16 }} contentContainerStyle={{ paddingHorizontal: 16, gap: 16 }}>
            {fields.map((f) => (
              <Pressable key={f.id} accessibilityRole="button" accessibilityLabel={`Browse ${f.name}`}
                onPress={() => router.navigate({ pathname: '/search', params: { category: f.id, at: Date.now() } })}
                style={({ pressed }) => ({ width: 160, gap: 8, opacity: pressed ? 0.7 : 1 })}>
                <FieldArt name={f.name} width={160} height={104} radius={16} />
                <Txt size="small" bold>{f.name}</Txt>
              </Pressable>
            ))}
          </ScrollView>
        </View>
      )}

      <Card title="My applications" icon="doc" tone="sky">
        {data.apps.total === 0
          ? <Txt size="small" colour="muted">No applications yet. Apply from a recommendation or a search result.</Txt>
          : (
            <Row style={{ columnGap: 24 }}>
              {Object.entries(counts).map(([status, n]) => (
                <View key={status} accessible accessibilityLabel={`${label(status)}: ${n}`}>
                  <Txt size="heading" accessibilityRole="text">{n}</Txt>
                  <Txt size="small" colour="muted">{label(status)}</Txt>
                </View>
              ))}
            </Row>
          )}
        <Row style={{ marginHorizontal: -8 }}>
          <Button kind="link" title="View all applications" onPress={() => router.navigate('/applications')} />
          <Button kind="link" title="Saved internships" onPress={() => router.push('/saved')} />
        </Row>
      </Card>
    </Screen>
  )
}
