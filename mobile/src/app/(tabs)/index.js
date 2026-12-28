/** Home: profile completeness, top matches, skills to learn next, application counts. */
import { router } from 'expo-router'
import { Pressable, View } from 'react-native'

import api from '../../api/client'
import { openInternship } from '../../components/internships'
import { Button, Card, Chip, ErrorAlert, LoadError, Loading, Row, Screen, Txt } from '../../components/ui'
import { useAuth } from '../../context/AuthContext'
import { useApi } from '../../hooks/useApi'
import { useReloadOnFocus } from '../../hooks/useReloadOnFocus'
import { useTheme } from '../../theme'
import { label } from '../../utils/format'
import { completeness } from '../../utils/profile'

export default function Home() {
  const { c } = useTheme()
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

  if (!data) return error ? <LoadError error={error} onRetry={reload} /> : <Loading />

  const { percent, next } = completeness(data.profile)
  const incomplete = data.recs.reason === 'PROFILE_INCOMPLETE'
  const counts = {}
  data.apps.items.forEach((a) => (counts[a.status] = (counts[a.status] || 0) + 1))

  return (
    <Screen onRefresh={reload} refreshing={loading}>
      <Txt size="title">Welcome, {user?.full_name.split(' ')[0]}</Txt>
      <ErrorAlert error={error} />

      <Card title="Profile completeness">
        <View accessible accessibilityRole="progressbar" accessibilityLabel="Profile completeness" accessibilityValue={{ min: 0, max: 100, now: percent }}
          style={{ height: 8, borderRadius: 4, overflow: 'hidden', backgroundColor: c.track }}>
          <View style={{ height: 8, width: `${percent}%`, backgroundColor: c.accent }} />
        </View>
        <Txt size="small" colour="muted">{percent}% complete</Txt>
        {next && <Button kind="secondary" title={`Next: ${next}`} onPress={() => router.navigate('/profile')} />}
      </Card>

      <Card title="Top matches">
        {data.recs.items.length === 0 ? (
          <Txt size="small" colour="muted">
            {incomplete ? 'Add skills or interests to your profile to get recommendations.' : 'No open internships match your eligibility right now.'}
          </Txt>
        ) : data.recs.items.map((r) => (
          <Pressable key={r.internship.id} accessibilityRole="button" accessibilityLabel={`${r.internship.title}, ${r.internship.company.name}, ${r.score_percent}% match`}
            onPress={() => openInternship(r.internship.id, 'recommendation')}
            style={({ pressed }) => ({ minHeight: 48, flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 6, borderBottomWidth: 1, borderColor: c.line, opacity: pressed ? 0.6 : 1 })}>
            <View style={{ flex: 1 }}>
              <Txt bold>{r.internship.title}</Txt>
              <Txt size="small" colour="muted">{r.internship.company.name}</Txt>
            </View>
            <Txt bold colour="link">{r.score_percent}%</Txt>
          </Pressable>
        ))}
        <Button kind="secondary" title="See all recommendations" onPress={() => router.navigate('/matches')} />
      </Card>

      <Card title="Skills to learn next">
        {data.gap.skills.length === 0 ? (
          <Txt size="small" colour="muted">
            {data.gap.based_on > 0 ? 'No missing skills across your top matches.' : incomplete ? 'Add skills to see what to learn.' : 'No matches to compare yet.'}
          </Txt>
        ) : data.gap.skills.slice(0, 5).map((g, n) => (
          <Txt key={g.skill.id} size="small">
            {n + 1}. <Txt size="small" bold>{g.skill.name}</Txt> (needed by {g.needed_by} of {data.gap.based_on})
          </Txt>
        ))}
      </Card>

      <Card title="My applications">
        {data.apps.total === 0
          ? <Txt size="small" colour="muted">No applications yet. Apply from a recommendation or a search result.</Txt>
          : <Row>{Object.entries(counts).map(([status, n]) => <Chip key={status} text={`${label(status)}: ${n}`} />)}</Row>}
        <Button kind="secondary" title="View all applications" onPress={() => router.navigate('/applications')} />
      </Card>

      <Button kind="secondary" title="Saved internships" onPress={() => router.push('/saved')} />
    </Screen>
  )
}
