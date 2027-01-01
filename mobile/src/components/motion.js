/**
 * Small movements that explain a change. Each one has a still version for phones set to reduce motion.
 * Only React Native's own Animated and LayoutAnimation are used.
 */
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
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

/**
 * A number that rolls when it changes, like a counter: a larger one comes from below, a smaller one from above.
 * `children(value)` draws it, so the text stays one normal text for screen readers.
 */
export function Roll({ value, children }) {
  const [shown, setShown] = useState({ now: value, before: null })
  const [step] = useState(() => new Animated.Value(1)) // 0: the old number is in place; 1: the new one is
  const [height, setHeight] = useState(0)
  if (value !== shown.now) setShown({ now: value, before: reduced ? null : shown.now })
  const { now, before } = shown

  // Before the first drawing of the new number, or it would be seen in place for a moment
  useLayoutEffect(() => {
    if (before == null) return
    step.setValue(0)
    const roll = Animated.timing(step, { toValue: 1, duration: 320, easing: Easing.out(Easing.cubic), useNativeDriver: true })
    roll.start(({ finished }) => { if (finished) setShown((s) => ({ ...s, before: null })) })
    return () => roll.stop()
  }, [now, before, step])

  const up = before == null || now >= before ? 1 : -1
  const move = (from, to) => ({ transform: [{ translateY: step.interpolate({ inputRange: [0, 1], outputRange: [from * height * up, to * height * up] }) }] })
  return (
    <View style={{ overflow: 'hidden' }} onLayout={(event) => setHeight(event.nativeEvent.layout.height)}>
      <Animated.View style={move(1, 0)}>{children(now)}</Animated.View>
      {before != null && (
        <Animated.View accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={[StyleSheet.absoluteFill, move(0, -1)]}>{children(before)}</Animated.View>
      )}
    </View>
  )
}

/** Call just before a state change that opens or closes part of a card: the same card then grows or shrinks. */
export function animateLayout() {
  if (!reduced) LayoutAnimation.configureNext({ duration: 200, create: { type: 'easeInEaseOut', property: 'opacity' }, update: { type: 'easeInEaseOut' } })
}

/** Distance shown for a drag of `distance` past an edge: follows the finger less and less, and never passes `limit`. */
export const rubberBand = (distance, limit = 48) => limit * (1 - 1 / (distance / limit + 1))
