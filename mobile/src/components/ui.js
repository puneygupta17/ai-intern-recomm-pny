/** Small building blocks shared by every screen. Touch targets are at least 48 dp high. */
import { useEffect, useState } from 'react'
import { ActivityIndicator, KeyboardAvoidingView, Pressable, RefreshControl, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native'

import { useTheme } from '../theme'

const SIZES = { title: 26, heading: 19, body: 16, small: 14, tiny: 13 }

export function Txt({ size = 'body', bold, colour = 'text', style, ...props }) {
  const { c } = useTheme()
  const heading = size === 'title' || size === 'heading'
  return <Text accessibilityRole={heading ? 'header' : undefined} {...props}
    style={[{ fontSize: SIZES[size], lineHeight: SIZES[size] * 1.4, color: c[colour], fontWeight: bold || heading ? '600' : '400' }, style]} />
}

/** A scrolling page. `onRefresh` adds pull-to-refresh. */
export function Screen({ children, onRefresh, refreshing = false, gap = 16 }) {
  const { c } = useTheme()
  return (
    <KeyboardAvoidingView behavior="padding" keyboardVerticalOffset={90} style={{ flex: 1, backgroundColor: c.page }}>
      <ScrollView contentContainerStyle={{ padding: 16, paddingBottom: 48, gap }} keyboardShouldPersistTaps="handled"
        refreshControl={onRefresh && <RefreshControl refreshing={refreshing} onRefresh={onRefresh} />}>
        {children}
      </ScrollView>
    </KeyboardAvoidingView>
  )
}

export function Card({ title, children, style }) {
  const { c } = useTheme()
  return (
    <View style={[{ backgroundColor: c.surface, borderRadius: 18, padding: 16, gap: 10 }, style]}>
      {title && <Txt size="heading">{title}</Txt>}
      {children}
    </View>
  )
}

export function Button({ title, onPress, kind = 'primary', disabled, busy, style, ...props }) {
  const { c } = useTheme()
  const look = {
    primary: { box: { backgroundColor: c.accent }, text: '#ffffff' },
    danger: { box: { backgroundColor: c.danger }, text: '#ffffff' },
    secondary: { box: { borderWidth: 1, borderColor: c.border }, text: c.text },
    link: { box: { paddingHorizontal: 4 }, text: c.link },
  }[kind]
  const off = disabled || busy
  return (
    <Pressable accessibilityRole="button" accessibilityState={{ disabled: Boolean(off), busy: Boolean(busy) }} disabled={off} onPress={onPress}
      style={({ pressed }) => [styles.button, look.box, { opacity: off ? 0.5 : pressed ? 0.7 : 1 }, style]} {...props}>
      <Text style={{ color: look.text, fontSize: 16, fontWeight: '600', textAlign: 'center' }}>{title}</Text>
    </Pressable>
  )
}

export const Row = ({ children, style }) => <View style={[{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, alignItems: 'center' }, style]}>{children}</View>

export function Field({ label, hint, invalid, style, ...props }) {
  const { c } = useTheme()
  return (
    <View style={{ gap: 6 }}>
      <Txt size="small" bold>{label}</Txt>
      <TextInput accessibilityLabel={label} accessibilityHint={hint} placeholderTextColor={c.muted}
        style={[styles.input, { color: c.text, borderColor: invalid ? c.danger : c.border, backgroundColor: c.surface }, style]} {...props} />
      {hint && <Txt size="tiny" colour={invalid ? 'onDanger' : 'muted'}>{hint}</Txt>}
    </View>
  )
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
  const [bg, fg] = {
    plain: [c.track, c.text], have: [c.successTint, c.onSuccess], missing: [c.warningTint, c.onWarning], tint: [c.tint, c.onTint],
  }[tone]
  if (!onPress) {
    return <View style={[styles.chip, { backgroundColor: bg }]}><Text style={{ color: fg, fontSize: 14 }}>{text}</Text></View>
  }
  return (
    <Pressable accessibilityRole="checkbox" accessibilityState={{ checked: Boolean(selected) }} accessibilityLabel={accessibilityLabel || text} onPress={onPress}
      style={[styles.chip, styles.toggle, { backgroundColor: selected ? c.accent : c.surface, borderColor: selected ? c.accent : c.border }]}>
      <Text style={{ color: selected ? '#ffffff' : c.text, fontSize: 15 }}>{selected ? '✓ ' : ''}{text}</Text>
    </Pressable>
  )
}

export function Alert({ kind = 'info', children }) {
  const { c } = useTheme()
  if (!children) return null
  const [bg, fg] = { info: [c.tint, 'onTint'], error: [c.dangerTint, 'onDanger'], success: [c.successTint, 'onSuccess'], warning: [c.warningTint, 'onWarning'] }[kind]
  return (
    <View accessibilityLiveRegion="polite" accessibilityRole={kind === 'error' ? 'alert' : undefined} style={{ backgroundColor: bg, borderRadius: 12, padding: 12 }}>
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

export function Loading({ label = 'Loading…' }) {
  const { c } = useTheme()
  const slow = useSlow(true)
  return (
    <View accessibilityLiveRegion="polite" style={[styles.centre, { backgroundColor: c.page }]}>
      <ActivityIndicator size="large" color={c.accent} />
      <Txt colour="muted">{label}</Txt>
      {slow && <Txt size="small" colour="muted" style={{ textAlign: 'center' }}>{WAKING}</Txt>}
    </View>
  )
}

export function Message({ title, message, action }) {
  const { c } = useTheme()
  return (
    <View style={[styles.centre, { backgroundColor: c.page }]}>
      <Txt size="heading" style={{ textAlign: 'center' }}>{title}</Txt>
      {message && <Txt colour="muted" style={{ textAlign: 'center' }}>{message}</Txt>}
      {action}
    </View>
  )
}

export const LoadError = ({ error, onRetry, title = 'Couldn’t load this page' }) =>
  <Message title={title} message={error.message} action={onRetry && <Button title="Try again" onPress={onRetry} />} />

const styles = StyleSheet.create({
  button: { minHeight: 48, borderRadius: 24, paddingHorizontal: 20, paddingVertical: 10, justifyContent: 'center' },
  input: { minHeight: 48, borderWidth: 1, borderRadius: 12, paddingHorizontal: 14, paddingVertical: 10, fontSize: 16 },
  chip: { borderRadius: 20, paddingHorizontal: 12, paddingVertical: 5 },
  toggle: { minHeight: 48, borderRadius: 24, justifyContent: 'center', borderWidth: 1, paddingHorizontal: 16 },
  centre: { flexGrow: 1, alignItems: 'center', justifyContent: 'center', padding: 32, gap: 14 },
})
