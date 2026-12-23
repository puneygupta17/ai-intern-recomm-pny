/**
 * Poster art for an internship field: simple shapes drawn in SVG, so there are no stock photos to license.
 * It fills its box and crops the sides; `whole` fits the full drawing in instead.
 */
const W = 'rgb(255 255 255 / 0.92)'
const M = 'rgb(255 255 255 / 0.5)'
const L = 'rgb(255 255 255 / 0.2)'
const line = { fill: 'none', stroke: W, strokeWidth: 5, strokeLinecap: 'round', strokeLinejoin: 'round' }

const ART = {
  web: <><rect x="60" y="38" width="200" height="126" rx="12" fill={L} /><path d="M60 62h200" stroke={M} strokeWidth="3" /><circle cx="76" cy="50" r="4" fill={W} /><circle cx="90" cy="50" r="4" fill={M} /><path d="M130 88l-24 24 24 24M190 88l24 24-24 24M170 82l-20 60" {...line} /></>,
  backend: <>{[40, 84, 128].map((y, n) => <g key={y}><rect x="80" y={y} width="160" height="34" rx="9" fill={n === 1 ? M : L} /><circle cx="100" cy={y + 17} r="5" fill={W} /><path d={`M160 ${y + 17}h60`} stroke={W} strokeWidth="5" strokeLinecap="round" /></g>)}</>,
  mobile: <><rect x="118" y="20" width="84" height="160" rx="16" fill={L} stroke={W} strokeWidth="5" /><rect x="132" y="42" width="56" height="44" rx="8" fill={M} /><rect x="132" y="96" width="56" height="12" rx="6" fill={W} /><rect x="132" y="116" width="38" height="12" rx="6" fill={M} /><path d="M150 164h20" {...line} /></>,
  science: <><path d="M50 160h220M50 160V40" stroke={M} strokeWidth="4" strokeLinecap="round" /><path d="M56 156c50 0 54-104 104-104s54 104 104 104" {...line} /><path d="M160 52v108" stroke={M} strokeWidth="3" strokeDasharray="6 8" />{[[96, 104], [122, 128], [198, 118], [226, 96]].map(([x, y]) => <circle key={x} cx={x} cy={y} r="7" fill={W} />)}</>,
  ml: <><path d="M80 60l80-20 80 40M80 60l80 60 80-40M80 140l80-100M80 140l80-20 80 20M160 40l80 100M160 120l80 20" stroke={M} strokeWidth="3" fill="none" />{[[80, 60], [80, 140], [160, 40], [160, 120], [240, 80], [240, 140]].map(([x, y]) => <circle key={`${x}${y}`} cx={x} cy={y} r="13" fill={W} />)}</>,
  analytics: <>{[[70, 60], [112, 92], [154, 74], [196, 116], [238, 100]].map(([x, h], n) => <rect key={x} x={x - 14} y={164 - h} width="28" height={h} rx="7" fill={n === 3 ? W : M} />)}<path d="M66 86l46-36 42 16 50-38 40 6" {...line} /></>,
  cloud: <><path d="M104 132a34 34 0 014-68 48 48 0 0192-8 38 38 0 0114 76z" fill={L} stroke={W} strokeWidth="5" /><path d="M160 172v-64M140 126l20-20 20 20" {...line} /></>,
  design: <><circle cx="126" cy="92" r="46" fill={M} /><rect x="146" y="78" width="84" height="84" rx="10" fill={L} stroke={W} strokeWidth="5" /><path d="M66 164C96 60 210 170 250 44" {...line} /><rect x="58" y="156" width="16" height="16" fill={W} /><rect x="242" y="36" width="16" height="16" fill={W} /></>,
  security: <><path d="M160 24l62 22v48c0 42-26 66-62 82-36-16-62-40-62-82V46z" fill={L} stroke={W} strokeWidth="5" /><rect x="134" y="92" width="52" height="42" rx="8" fill={W} /><path d="M144 92V78a16 16 0 0132 0v14" {...line} /></>,
  iot: <><rect x="112" y="52" width="96" height="96" rx="12" fill={L} stroke={W} strokeWidth="5" /><rect x="138" y="78" width="44" height="44" rx="6" fill={W} /><path d="M112 76H70M112 100H56M112 124H70M208 76h42M208 100h56M208 124h42M136 52V26M160 52V18M184 52V26M136 148v26M160 148v34M184 148v26" stroke={M} strokeWidth="5" strokeLinecap="round" /></>,
  marketing: <><path d="M96 84v38l28 4 92 38V42l-92 38z" fill={L} stroke={W} strokeWidth="5" strokeLinejoin="round" /><path d="M124 128l10 42h22l-10-36" {...line} /><path d="M236 82a28 28 0 010 42M254 64a54 54 0 010 78" {...line} stroke={M} /></>,
  business: <><circle cx="122" cy="102" r="54" fill={L} /><path d="M122 102V48a54 54 0 0148 78z" fill={W} /><path d="M196 164v-36M222 164v-62M248 164V74" stroke={M} strokeWidth="16" strokeLinecap="round" /></>,
}

export default function FieldArt({ field, whole = false, className = '' }) {
  return (
    <svg viewBox="0 0 320 200" preserveAspectRatio={`xMidYMid ${whole ? 'meet' : 'slice'}`} aria-hidden="true" className={className}
      style={{ background: `linear-gradient(145deg, ${field.from}, ${field.to})` }}>
      <circle cx="292" cy="16" r="82" fill="rgb(255 255 255 / 0.08)" />
      <circle cx="18" cy="190" r="64" fill="rgb(255 255 255 / 0.06)" />
      {ART[field.key]}
    </svg>
  )
}
