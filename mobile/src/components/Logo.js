/** The brand, as on the website: the ampersand mark (frontend/public/favicon.svg) plus the wordmark. */
import { useId } from 'react'
import { Text, View } from 'react-native'
import Svg, { Circle, Defs, LinearGradient, Path, Rect, Stop } from 'react-native-svg'

import { TYPE, useTheme } from '../theme'

export const BRAND = { from: '#2997ff', to: '#0055d4' }

/** The ampersand alone, in a 64 × 64 box. */
export const LogoShape = () => (
  <>
    <Path d="M48.5 50.5 23 25C18 19.5 21 13.5 27.5 13.5c6.5 0 9.5 6 5 11C28 29.5 14.5 31.5 14.5 41c0 6 5 9.5 11 9.5C38 50.5 48 44.5 48 33.5"
      fill="none" stroke="#fff" strokeWidth={6.5} strokeLinecap="round" strokeLinejoin="round" />
    <Circle cx="48" cy="21.5" r="4.7" fill="#7de3ff" />
  </>
)

export function LogoMark({ size = 40 }) {
  const id = useId()
  return (
    <Svg width={size} height={size} viewBox="0 0 64 64">
      <Defs><LinearGradient id={id} x1="0" y1="0" x2="1" y2="1"><Stop offset="0" stopColor={BRAND.from} /><Stop offset="1" stopColor={BRAND.to} /></LinearGradient></Defs>
      <Rect width="64" height="64" rx="15" fill={`url(#${id})`} />
      <LogoShape />
    </Svg>
  )
}

export default function Logo() {
  const { c } = useTheme()
  return (
    <View accessible accessibilityRole="image" accessibilityLabel="intern&INTERN" style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
      <LogoMark />
      <Text style={[TYPE.heading, { color: c.text, fontWeight: '500' }]}>
        intern<Text style={{ color: c.link, fontWeight: '600' }}>&</Text><Text style={{ fontWeight: '700' }}>INTERN</Text>
      </Text>
    </View>
  )
}
