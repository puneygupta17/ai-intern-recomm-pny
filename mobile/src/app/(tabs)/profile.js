/** The Profile tab: how complete the profile is, a summary of each section, and Log out. */
import { router } from 'expo-router'
import { useState } from 'react'
import { Pressable, View } from 'react-native'

import api from '../../api/client'
import { Button, Card, LoadError, Loading, Screen, Txt } from '../../components/ui'
import { useAuth } from '../../context/AuthContext'
import { useApi } from '../../hooks/useApi'
import { useReloadOnFocus } from '../../hooks/useReloadOnFocus'
import { useTheme } from '../../theme'
import { label } from '../../utils/format'
import { completeness } from '../../utils/profile'

function names(list, none) {
  if (!list.length) return none
  return list.slice(0, 3).join(', ') + (list.length > 3 ? ` and ${list.length - 3} more` : '')
}

function sections(p) {
  const education = [p.degree?.name, p.branch?.name, p.year_of_study && `Year ${p.year_of_study}`, p.cgpa != null && `CGPA ${p.cgpa}`]
  return [
    { path: '/profile/education', title: 'Education', summary: education.filter(Boolean).join(' · ') || 'Not added yet' },
    { path: '/profile/skills', title: 'Skills', summary: names(p.skills.map((s) => s.skill.name), 'No skills yet') },
    { path: '/profile/preferences', title: 'Interests and preferences',
      summary: `${names(p.interests.map((i) => i.name), 'No interests yet')} · Work mode: ${label(p.work_mode)}` },
    { path: '/profile/resume', title: 'Resume', summary: p.resume?.original_filename ?? 'No resume uploaded' },
    { path: '/profile/account', title: 'Account and privacy', summary: 'Privacy policy, delete my account' },
  ]
}

export default function ProfileTab() {
  const { c } = useTheme()
  const { user, logout } = useAuth()
  const [leaving, setLeaving] = useState(false)
  const { data: profile, error, loading, reload } = useApi((signal) => api.get('/students/me/profile', { signal }).then((r) => r.data), [])
  useReloadOnFocus(reload)

  async function onLogout() {
    setLeaving(true)
    try {
      await logout()
    } finally {
      setLeaving(false)
    }
  }

  const logoutButton = <Button kind="secondary" title={leaving ? 'Logging out…' : 'Log out'} busy={leaving} onPress={onLogout} />
  if (!profile) {
    if (loading) return <Loading />
    return <Screen><LoadError error={error} onRetry={reload} />{logoutButton}</Screen>
  }

  const { percent, next } = completeness(profile)
  return (
    <Screen onRefresh={reload} refreshing={loading}>
      <Card>
        <Txt size="heading">{user?.full_name}</Txt>
        <Txt size="small" colour="muted">{user?.email}</Txt>
        <View accessible accessibilityRole="progressbar" accessibilityLabel="Profile completeness" accessibilityValue={{ min: 0, max: 100, now: percent }}
          style={{ height: 8, borderRadius: 4, overflow: 'hidden', backgroundColor: c.track }}>
          <View style={{ height: 8, width: `${percent}%`, backgroundColor: c.accent }} />
        </View>
        <Txt size="small" colour="muted">{percent}% complete{next ? ` · Next: ${next}` : ''}</Txt>
      </Card>
      <Card style={{ paddingVertical: 4, gap: 0 }}>
        {sections(profile).map((s, index) => (
          <Pressable key={s.path} accessibilityRole="button" accessibilityLabel={`${s.title}: ${s.summary}`} onPress={() => router.push(s.path)}
            style={({ pressed }) => ({ minHeight: 64, paddingVertical: 12, flexDirection: 'row', alignItems: 'center', gap: 12,
              borderTopWidth: index ? 1 : 0, borderColor: c.line, opacity: pressed ? 0.6 : 1 })}>
            <View style={{ flex: 1 }}>
              <Txt bold>{s.title}</Txt>
              <Txt size="small" colour="muted" numberOfLines={2}>{s.summary}</Txt>
            </View>
            <Txt colour="muted">›</Txt>
          </Pressable>
        ))}
      </Card>
      {logoutButton}
    </Screen>
  )
}
