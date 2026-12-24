/** The five tabs a student sees after logging in. */
import Ionicons from '@expo/vector-icons/Ionicons'
import { Tabs } from 'expo-router'

import { useTheme } from '../../theme'

const TABS = [
  ['index', 'Home', 'home'],
  ['matches', 'For you', 'sparkles'],
  ['search', 'Search', 'search'],
  ['applications', 'Applications', 'document-text'],
  ['profile', 'Profile', 'person'],
]

export default function TabLayout() {
  const { c } = useTheme()
  return (
    <Tabs screenOptions={{ tabBarActiveTintColor: c.link, tabBarInactiveTintColor: c.muted, tabBarLabelStyle: { fontSize: 11 } }}>
      {TABS.map(([name, title, icon]) => (
        <Tabs.Screen key={name} name={name}
          options={{ title, tabBarIcon: ({ color, size, focused }) => <Ionicons name={focused ? icon : `${icon}-outline`} color={color} size={size} /> }} />
      ))}
    </Tabs>
  )
}
