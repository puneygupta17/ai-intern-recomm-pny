/**
 * Small movements that explain a change. Each one has a still version for phones set to reduce motion.
 * Only React Native's own Animated and LayoutAnimation are used.
 */
import { useEffect, useRef, useState } from 'react'
import { AccessibilityInfo, Animated, Easing, LayoutAnimation, StyleSheet, View } from 'react-native'

let reduced = false
AccessibilityInfo.isReduceMotionEnabled().then((value) => { reduced = value }).catch(() => {})
AccessibilityInfo.addEventListener('reduceMotionChanged', (value) => { reduced = value })
export const motionReduced = () => reduced

/** Pulse to confirm: grows and settles each time `on` becomes true, and also at first with `atStart`. */
export function Pulse({ on, atStart = false, style, children }) {
  const [scale] = useState(() => new Animated.Value(1))
  const before = useRef(atStart ? false : on)
  useEffect(() => {
    const turnedOn = on && !before.current
    before.current = on
    if (!turnedOn || reduced) return
    const pulse = Animated.sequence([
      Animated.timing(scale, { toValue: 1.24, duration: 120, easing: Easing.out(Easing.quad), useNativeDriver: true }),
      Animated.spring(scale, { toValue: 1, friction: 4, tension: 160, useNativeDriver: true }),
    ])
    pulse.start()
    return () => {
      pulse.stop()
      scale.setValue(1)
    }
  }, [on, scale])
  return <Animated.View style={[style, { transform: [{ scale }] }]}>{children}</Animated.View>
}

/** Two icons in one place: one fades out and blurs while the other becomes sharp (the blur needs Android 12). */
export function Crossfade({ on, whenOn, whenOff }) {
  const [shown] = useState(() => new Animated.Value(on ? 1 : 0))
  useEffect(() => {
    const fade = Animated.timing(shown, { toValue: on ? 1 : 0, duration: reduced ? 0 : 200, useNativeDriver: false })
    fade.start()
    return () => fade.stop()
  }, [on, shown])
  const layer = (from, to) => ({ opacity: shown.interpolate({ inputRange: [0, 1], outputRange: [from, to] }),
    filter: [{ blur: shown.interpolate({ inputRange: [0, 1], outputRange: [4 * (1 - from), 4 * (1 - to)] }) }] })
  return (
    <View>
      <Animated.View style={layer(1, 0)}>{whenOff}</Animated.View>
      <Animated.View style={[StyleSheet.absoluteFill, layer(0, 1)]}>{whenOn}</Animated.View>
    </View>
  )
}

/** Uncovers its content from left to right: a mask slides over it while the content itself stays in place. */
export function Reveal({ children }) {
  const [width, setWidth] = useState(0)
  const [shown] = useState(() => new Animated.Value(0))
  useEffect(() => {
    if (!width) return
    const wipe = Animated.timing(shown, { toValue: 1, duration: reduced ? 0 : 560, easing: Easing.out(Easing.cubic), useNativeDriver: true })
    wipe.start()
    return () => wipe.stop()
  }, [shown, width])
  const slide = (from) => ({ transform: [{ translateX: shown.interpolate({ inputRange: [0, 1], outputRange: [from, 0] }) }] })
  return (
    <View onLayout={(event) => setWidth(event.nativeEvent.layout.width)} style={{ overflow: 'hidden' }}>
      <Animated.View style={[{ overflow: 'hidden', opacity: width ? 1 : 0 }, slide(-width)]}>
        <Animated.View style={slide(width)}>{children}</Animated.View>
      </Animated.View>
    </View>
  )
}

/** Call just before a state change that opens or closes part of a card: the same card then grows or shrinks. */
export function animateLayout() {
  if (!reduced) LayoutAnimation.configureNext({ duration: 200, create: { type: 'easeInEaseOut', property: 'opacity' }, update: { type: 'easeInEaseOut' } })
}

/** Distance shown for a drag of `distance` past an edge: follows the finger less and less, and never passes `limit`. */
export const rubberBand = (distance, limit = 48) => limit * (1 - 1 / (distance / limit + 1))
