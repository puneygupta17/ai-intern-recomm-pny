/** Poster art of an internship field, the same drawings as on the website (frontend/src/effects/FieldArt.jsx). Decorative. */
import { useId } from 'react'
import { View } from 'react-native'
import Svg, { Circle, Defs, G, LinearGradient, Path, Rect, Stop } from 'react-native-svg'

import { FIELDS } from '../utils/fields'
import { BRAND, LogoShape } from './Logo'

const W = 'rgba(255,255,255,0.92)'
const M = 'rgba(255,255,255,0.5)'
const L = 'rgba(255,255,255,0.2)'
const line = { fill: 'none', stroke: W, strokeWidth: 5, strokeLinecap: 'round', strokeLinejoin: 'round' }

const ART = {
  web: <><Rect x="60" y="38" width="200" height="126" rx="12" fill={L} /><Path d="M60 62h200" stroke={M} strokeWidth="3" /><Circle cx="76" cy="50" r="4" fill={W} /><Circle cx="90" cy="50" r="4" fill={M} /><Path d="M130 88l-24 24 24 24M190 88l24 24-24 24M170 82l-20 60" {...line} /></>,
  backend: <>{[40, 84, 128].map((y, n) => <G key={y}><Rect x="80" y={y} width="160" height="34" rx="9" fill={n === 1 ? M : L} /><Circle cx="100" cy={y + 17} r="5" fill={W} /><Path d={`M160 ${y + 17}h60`} stroke={W} strokeWidth="5" strokeLinecap="round" /></G>)}</>,
  mobile: <><Rect x="118" y="20" width="84" height="160" rx="16" fill={L} stroke={W} strokeWidth="5" /><Rect x="132" y="42" width="56" height="44" rx="8" fill={M} /><Rect x="132" y="96" width="56" height="12" rx="6" fill={W} /><Rect x="132" y="116" width="38" height="12" rx="6" fill={M} /><Path d="M150 164h20" {...line} /></>,
  science: <><Path d="M50 160h220M50 160V40" stroke={M} strokeWidth="4" strokeLinecap="round" /><Path d="M56 156c50 0 54-104 104-104s54 104 104 104" {...line} /><Path d="M160 52v108" stroke={M} strokeWidth="3" strokeDasharray="6 8" />{[[96, 104], [122, 128], [198, 118], [226, 96]].map(([x, y]) => <Circle key={x} cx={x} cy={y} r="7" fill={W} />)}</>,
  ml: <><Path d="M80 60l80-20 80 40M80 60l80 60 80-40M80 140l80-100M80 140l80-20 80 20M160 40l80 100M160 120l80 20" stroke={M} strokeWidth="3" fill="none" />{[[80, 60], [80, 140], [160, 40], [160, 120], [240, 80], [240, 140]].map(([x, y]) => <Circle key={`${x}${y}`} cx={x} cy={y} r="13" fill={W} />)}</>,
  analytics: <>{[[70, 60], [112, 92], [154, 74], [196, 116], [238, 100]].map(([x, h], n) => <Rect key={x} x={x - 14} y={164 - h} width="28" height={h} rx="7" fill={n === 3 ? W : M} />)}<Path d="M66 86l46-36 42 16 50-38 40 6" {...line} /></>,
  cloud: <><Path d="M104 132a34 34 0 014-68 48 48 0 0192-8 38 38 0 0114 76z" fill={L} stroke={W} strokeWidth="5" /><Path d="M160 172v-64M140 126l20-20 20 20" {...line} /></>,
  design: <><Circle cx="126" cy="92" r="46" fill={M} /><Rect x="146" y="78" width="84" height="84" rx="10" fill={L} stroke={W} strokeWidth="5" /><Path d="M66 164C96 60 210 170 250 44" {...line} /><Rect x="58" y="156" width="16" height="16" fill={W} /><Rect x="242" y="36" width="16" height="16" fill={W} /></>,
  security: <><Path d="M160 24l62 22v48c0 42-26 66-62 82-36-16-62-40-62-82V46z" fill={L} stroke={W} strokeWidth="5" /><Rect x="134" y="92" width="52" height="42" rx="8" fill={W} /><Path d="M144 92V78a16 16 0 0132 0v14" {...line} /></>,
  iot: <><Rect x="112" y="52" width="96" height="96" rx="12" fill={L} stroke={W} strokeWidth="5" /><Rect x="138" y="78" width="44" height="44" rx="6" fill={W} /><Path d="M112 76H70M112 100H56M112 124H70M208 76h42M208 100h56M208 124h42M136 52V26M160 52V18M184 52V26M136 148v26M160 148v34M184 148v26" stroke={M} strokeWidth="5" strokeLinecap="round" /></>,
  marketing: <><Path d="M96 84v38l28 4 92 38V42l-92 38z" fill={L} stroke={W} strokeWidth="5" strokeLinejoin="round" /><Path d="M124 128l10 42h22l-10-36" {...line} /><Path d="M236 82a28 28 0 010 42M254 64a54 54 0 010 78" {...line} stroke={M} /></>,
  business: <><Circle cx="122" cy="102" r="54" fill={L} /><Path d="M122 102V48a54 54 0 0148 78z" fill={W} /><Path d="M196 164v-36M222 164v-62M248 164V74" stroke={M} strokeWidth="16" strokeLinecap="round" /></>,
  // Categories without a drawing show the logo
  other: <G x={96} y={36} scale={2}><LogoShape /></G>,
}
const OTHER = { key: 'other', from: BRAND.from, to: BRAND.to }

/** `name` is the category name from the API. The drawing fills the box; its sides are cropped. */
export default function FieldArt({ name, width, height, radius = 12 }) {
  const id = useId()
  const field = FIELDS.find((f) => f.name === name) ?? OTHER
  return (
    <View style={{ width, height, borderRadius: radius, overflow: 'hidden' }} accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
      <Svg width={width} height={height} viewBox="0 0 320 200" preserveAspectRatio="xMidYMid slice">
        <Defs><LinearGradient id={id} x1="0" y1="0" x2="1" y2="1"><Stop offset="0" stopColor={field.from} /><Stop offset="1" stopColor={field.to} /></LinearGradient></Defs>
        <Rect width="320" height="200" fill={`url(#${id})`} />
        <Circle cx="292" cy="16" r="82" fill="rgba(255,255,255,0.08)" />
        <Circle cx="18" cy="190" r="64" fill="rgba(255,255,255,0.06)" />
        {ART[field.key]}
      </Svg>
    </View>
  )
}
