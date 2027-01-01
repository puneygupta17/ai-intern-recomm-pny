/** Small building blocks shared by every screen. Touch targets are at least 48 dp high. Design rules: see theme.js. */
import { createContext, useContext, useEffect, useState } from 'react'
import { AccessibilityInfo, Animated, KeyboardAvoidingView, Pressable, RefreshControl, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native'

import { TYPE, useTheme } from '../theme'
import Icon from './Icon'
import { LogoMark } from './Logo'
import { Crossfade, Pulse, Reveal } from './motion'

/** How much of a screen's top and bottom is under the floating bars (set by Frame). */
export const FrameInsets = createContext({ top: 0, bottom: 0 })

export function Txt({ size = 'body', bold, colour = 'text', style, ...props }) {
  const { c } = useTheme()
  const heading = size === 'title' || size === 'heading'
  return <Text accessibilityRole={heading ? 'header' : undefined} {...props}
    style={[TYPE[size], { color: c[colour], fontWeight: size === 'title' ? '700' : bold || heading ? '600' : '400' }, style]} />
}

/** A scrolling page. `onRefresh` adds pull-to-refresh; `footer` stays at the bottom, in reach of the thumb. */
export function Screen({ children, onRefresh, refreshing = false, gap = 16, footer }) {
  const { c } = useTheme()
  const { top, bottom } = useContext(FrameInsets)
  return (
    <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
      <ScrollView contentContainerStyle={{ flexGrow: 1, padding: 16, paddingTop: top + 16, paddingBottom: (footer ? 0 : bottom) + 32, gap }} keyboardShouldPersistTaps="handled"
        refreshControl={onRefresh && <RefreshControl refreshing={refreshing} onRefresh={onRefresh} progressViewOffset={top} />}>
        {children}
      </ScrollView>
      {footer && (
        <View style={[styles.footer, { paddingBottom: bottom + 16, backgroundColor: c.surface, borderColor: c.line, boxShadow: c.shadow }]}>{footer}</View>
      )}
    </KeyboardAvoidingView>
  )
}

/** The title of a tab's page, with an optional line below it. `region` adds the website's note on which country it covers. */
export const PageTitle = ({ title, note, region }) => (
  <View style={{ gap: 4, paddingVertical: 8 }}>
    <Txt size="title">{title}</Txt>
    {typeof note === 'string' ? <Txt colour="muted">{note}</Txt> : note}
    {region && <Row style={{ paddingTop: 4 }}><Chip tone="tint" text="Internships in India only" /></Row>}
  </View>
)

/** Background and text colour of each tone, used by chips and icon tiles. */
const tones = (c) => ({
  plain: [c.track, c.text], have: [c.successTint, c.onSuccess], missing: [c.warningTint, c.onWarning], tint: [c.tint, c.onTint],
  sky: [c.sky, c.onSky], violet: [c.violet, c.onViolet], danger: [c.dangerTint, c.onDanger],
})

/** An icon on a small tinted square. */
export function IconTile({ icon, tone = 'tint' }) {
  const { c } = useTheme()
  const [bg, fg] = tones(c)[tone]
  return <View style={[styles.tile, { backgroundColor: bg }]}><Icon name={icon} color={fg} /></View>
}

/** A sheet of glass: see-through, with a bright edge and a soft shadow. */
export function Card({ title, icon, tone, children, style }) {
  const { c } = useTheme()
  return (
    <View style={[{ backgroundColor: c.glass, borderWidth: 1, borderColor: c.edge, boxShadow: c.shadow, borderRadius: 24, padding: 16, gap: 16 }, style]}>
      {title && (icon
        ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 16 }}><IconTile icon={icon} tone={tone} /><Txt size="heading" style={{ flex: 1 }}>{title}</Txt></View>
        : <Txt size="heading">{title}</Txt>)}
      {children}
    </View>
  )
}

/** One `primary` button per screen or dialog, for what the student most likely wants next. */
export function Button({ title, onPress, kind = 'primary', disabled, busy, style, ...props }) {
  const { c } = useTheme()
  const look = {
    primary: { box: { backgroundColor: c.accent }, text: '#ffffff' },
    danger: { box: { backgroundColor: c.danger }, text: '#ffffff' },
    secondary: { box: { backgroundColor: c.inner, borderWidth: 1, borderColor: c.border }, text: c.link },
    link: { box: { paddingHorizontal: 8 }, text: c.link },
  }[kind]
  const off = disabled || busy
  return (
    <Pressable accessibilityRole="button" accessibilityState={{ disabled: Boolean(off), busy: Boolean(busy) }} disabled={off} onPress={onPress}
      style={({ pressed }) => [styles.button, look.box, { opacity: off ? 0.5 : pressed ? 0.7 : 1 }, style]} {...props}>
      <Text style={[TYPE.body, { color: look.text, fontWeight: '600', textAlign: 'center' }]}>{title}</Text>
    </Pressable>
  )
}

/**
 * An icon with its word below it. `label` is the longer name for screen readers and must contain `text`.
 * When `on` changes, the outline and the filled icon cross-fade; turning on is confirmed with a pulse.
 */
export function IconButton({ icon, text, label, onPress, disabled, on = false }) {
  const { c } = useTheme()
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ disabled: Boolean(disabled) }} disabled={disabled} onPress={onPress}
      style={({ pressed }) => [styles.icon, { backgroundColor: on ? c.tint : c.inner, borderColor: on ? c.tint : c.border, opacity: disabled ? 0.5 : pressed ? 0.7 : 1 }]}>
      <Pulse on={on}>
        <Crossfade on={on} whenOff={<Icon name={icon} color={c.muted} />} whenOn={<Icon name={icon} color={c.onTint} fill={c.onTint} />} />
      </Pulse>
      <Txt size="small" numberOfLines={1} maxFontSizeMultiplier={1.25} colour={on ? 'onTint' : 'muted'}>{text}</Txt>
    </Pressable>
  )
}

export function ProgressBar({ percent, label }) {
  const { c } = useTheme()
  return (
    <View accessible accessibilityRole="progressbar" accessibilityLabel={label} accessibilityValue={{ min: 0, max: 100, now: percent }}
      style={{ height: 8, borderRadius: 4, overflow: 'hidden', backgroundColor: c.track }}>
      <Reveal><View style={{ height: 8, width: `${percent}%`, borderRadius: 4, backgroundColor: c.accent }} /></Reveal>
    </View>
  )
}

export const Row = ({ children, style }) => <View style={[{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, alignItems: 'center' }, style]}>{children}</View>

export function Field({ label, hint, invalid, style, ...props }) {
  const { c } = useTheme()
  return (
    <View style={{ gap: 8 }}>
      <Txt size="small" bold>{label}</Txt>
      <TextInput accessibilityLabel={label} accessibilityHint={hint} placeholderTextColor={c.muted}
        style={[styles.input, { color: c.text, borderColor: invalid ? c.danger : c.border, backgroundColor: c.inner }, style]} {...props} />
      {hint && <Txt size="small" colour={invalid ? 'onDanger' : 'muted'}>{hint}</Txt>}
    </View>
  )
}

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
/** Checks the address when the student leaves the field, not while they are still typing it. */
export function EmailField({ value, ...props }) {
  const [left, setLeft] = useState(false)
  const wrong = left && value.trim() !== '' && !EMAIL.test(value.trim())
  return <Field label="Email" value={value} keyboardType="email-address" autoCapitalize="none" autoCorrect={false} autoComplete="email"
    onBlur={() => setLeft(true)} invalid={wrong} hint={wrong ? 'Enter a full address, such as name@example.com.' : undefined} {...props} />
}

export function PasswordField(props) {
  const [shown, setShown] = useState(false)
  return (
    <View>
      <Field autoCapitalize="none" autoCorrect={false} secureTextEntry={!shown} maxLength={128} {...props} />
      <Button kind="link" title={shown ? 'Hide password' : 'Show password'} onPress={() => setShown(!shown)} style={{ alignSelf: 'flex-end' }} />
    </View>
  )
}

/** A pill. With `onPress` it is a toggle. */
export function Chip({ text, tone = 'plain', selected, onPress, accessibilityLabel }) {
  const { c } = useTheme()
  const [bg, fg] = tones(c)[tone]
  if (!onPress) {
    return <View style={[styles.chip, { backgroundColor: bg }]}><Text style={[TYPE.small, { color: fg }]}>{text}</Text></View>
  }
  return (
    <Pressable accessibilityRole="checkbox" accessibilityState={{ checked: Boolean(selected) }} accessibilityLabel={accessibilityLabel || text} onPress={onPress}
      style={[styles.chip, styles.toggle, { backgroundColor: selected ? c.accent : c.inner, borderColor: selected ? c.accent : c.border }]}>
      <Text style={[TYPE.body, { color: selected ? '#ffffff' : c.text }]}>{selected ? '✓ ' : ''}{text}</Text>
    </Pressable>
  )
}

export function Alert({ kind = 'info', children }) {
  const { c } = useTheme()
  if (!children) return null
  const [bg, fg] = { info: [c.tint, 'onTint'], error: [c.dangerTint, 'onDanger'], success: [c.successTint, 'onSuccess'], warning: [c.warningTint, 'onWarning'] }[kind]
  return (
    <View accessibilityLiveRegion="polite" accessibilityRole={kind === 'error' ? 'alert' : undefined} style={{ backgroundColor: bg, borderRadius: 16, padding: 16 }}>
      <Txt size="small" colour={fg}>{children}</Txt>
    </View>
  )
}

/** An API error; a 422 also lists the fields that were refused. */
export function ErrorAlert({ error }) {
  if (!error) return null
  const fields = Array.isArray(error.details) ? error.details.filter((d) => d?.message).map((d) => `\n• ${d.field ? `${d.field}: ` : ''}${d.message}`).join('') : ''
  return <Alert kind="error">{error.message}{fields}</Alert>
}

/** True once `waiting` has lasted 6 seconds: the free server is probably waking up. */
function useSlow(waiting) {
  const [slow, setSlow] = useState(false)
  useEffect(() => {
    if (!waiting) return
    const timer = setTimeout(() => setSlow(true), 6000)
    return () => {
      clearTimeout(timer)
      setSlow(false)
    }
  }, [waiting])
  return slow
}

const WAKING = 'Waking up the server. This can take about a minute.'

/** Below a button whose request may be the first one in a while. */
export function SlowNote({ waiting }) {
  return useSlow(waiting) ? <Alert>{WAKING}</Alert> : null
}

/** A slow fade in and out, or a still shape when the phone is set to reduce motion. */
function usePulse() {
  const [opacity] = useState(() => new Animated.Value(1))
  useEffect(() => {
    const step = (toValue) => Animated.timing(opacity, { toValue, duration: 800, useNativeDriver: true })
    const pulse = Animated.loop(Animated.sequence([step(0.4), step(1)]))
    let shown = true
    AccessibilityInfo.isReduceMotionEnabled().then((reduced) => { if (shown && !reduced) pulse.start() })
    return () => {
      shown = false
      pulse.stop()
    }
  }, [opacity])
  return opacity
}

/** Loading placeholder, as on the website: cards in the shape of what is coming. Screen readers get only `label`. */
export function Placeholder({ label = 'Loading…' }) {
  const { c } = useTheme()
  const opacity = usePulse()
  const slow = useSlow(true)
  const bar = (width, height = 16) => <View style={{ width, height, borderRadius: 8, backgroundColor: c.track }} />
  return (
    <View style={{ gap: 16 }}>
      <View accessible accessibilityRole="progressbar" accessibilityLabel={label} accessibilityLiveRegion="polite">
        <Animated.View style={{ gap: 16, opacity }}>
          {[1, 2, 3].map((k) => (
            <Card key={k}>
              <View style={{ flexDirection: 'row', gap: 16 }}>{bar(48, 48)}<View style={{ flex: 1, gap: 8 }}>{bar('80%', 24)}{bar('48%')}</View></View>
              {bar('64%')}
              <Row>{bar(64, 24)}{bar(80, 24)}{bar(56, 24)}</Row>
            </Card>
          ))}
        </Animated.View>
      </View>
      {slow && <Alert>{WAKING}</Alert>}
    </View>
  )
}

export const Loading = ({ label }) => <Screen><Placeholder label={label} /></Screen>

/** While the app starts: the logo, in the same place as on the splash screen. */
export function Starting({ label }) {
  const slow = useSlow(true)
  return (
    <View accessibilityLiveRegion="polite" style={styles.centre}>
      <LogoMark size={96} />
      <Txt colour="muted">{label}</Txt>
      {slow && <Txt size="small" colour="muted" style={{ textAlign: 'center' }}>{WAKING}</Txt>}
    </View>
  )
}

export function Message({ title, message, action }) {
  return (
    <View style={styles.centre}>
      <Txt size="heading" style={{ textAlign: 'center' }}>{title}</Txt>
      {message && <Txt colour="muted" style={{ textAlign: 'center' }}>{message}</Txt>}
      {action}
    </View>
  )
}

export const LoadError = ({ error, onRetry, title = 'Couldn’t load this page' }) =>
  <Message title={title} message={error.message} action={onRetry && <Button title="Try again" onPress={onRetry} />} />

const styles = StyleSheet.create({
  button: { minHeight: 48, borderRadius: 24, paddingHorizontal: 16, paddingVertical: 8, justifyContent: 'center' },
  tile: { width: 40, height: 40, borderRadius: 12, alignItems: 'center', justifyContent: 'center' },
  icon: { minWidth: 64, minHeight: 56, borderRadius: 16, borderWidth: 1, paddingHorizontal: 8, paddingVertical: 4, alignItems: 'center', justifyContent: 'center' },
  footer: { borderTopWidth: 1, borderTopLeftRadius: 24, borderTopRightRadius: 24, padding: 16, gap: 16 },
  // No lineHeight: with it, Android cuts off the text in a field.
  input: { minHeight: 48, borderWidth: 1, borderRadius: 16, paddingHorizontal: 16, paddingVertical: 8, fontSize: TYPE.body.fontSize },
  chip: { borderRadius: 16, paddingHorizontal: 8, paddingVertical: 4 },
  toggle: { minHeight: 48, borderRadius: 24, justifyContent: 'center', borderWidth: 1, paddingHorizontal: 16 },
  centre: { flexGrow: 1, alignItems: 'center', justifyContent: 'center', padding: 32, gap: 16 },
})
