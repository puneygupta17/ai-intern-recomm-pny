/** The five tabs a student sees after logging in. The bar itself is see-through: Frame draws the glass beneath it. */
import { Tabs } from 'expo-router'
import { Text } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'

import Frame, { TAB_BAR } from '../../components/Frame'
import Icon from '../../components/Icon'
import { TYPE, useTheme } from '../../theme'

const TABS = [
  ['index', 'Home', 'home'],
  ['matches', 'For you', 'spark'],
  ['search', 'Search', 'search'],
  ['applications', 'Applied', 'doc'], // "Applications" does not fit at the smallest text size
  ['profile', 'Profile', 'user'],
]

export default function TabLayout() {
  const { c } = useTheme()
  const safe = useSafeAreaInsets()
  const bar = {
    position: 'absolute', height: TAB_BAR.height, marginHorizontal: TAB_BAR.margin, marginBottom: safe.bottom + TAB_BAR.gap,
    paddingTop: 0, paddingBottom: 0, paddingHorizontal: 8, backgroundColor: 'transparent', borderTopWidth: 0, elevation: 0,
  }
  return (
    <Tabs screenLayout={({ children }) => <Frame tabs>{children}</Frame>}
      screenOptions={{ headerShown: false, tabBarActiveTintColor: c.link, tabBarInactiveTintColor: c.muted, tabBarStyle: bar, tabBarItemStyle: { paddingVertical: 8, paddingHorizontal: 0 } }}>
      {TABS.map(([name, title, icon]) => (
        <Tabs.Screen key={name} name={name} options={{
          title,
          tabBarIcon: ({ color, focused }) => <Icon name={icon} color={color} fill={focused ? c.tint : 'none'} />,
          // Five labels share one line: with large system text they would be cut off, so they keep their size.
          tabBarLabel: ({ color, focused }) => (
            <Text numberOfLines={1} maxFontSizeMultiplier={1} style={[TYPE.small, { color, fontWeight: focused ? '600' : '400' }]}>{title}</Text>
          ),
        }} />
      ))}
    </Tabs>
  )
}
