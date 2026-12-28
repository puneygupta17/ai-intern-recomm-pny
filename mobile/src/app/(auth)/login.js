/** FR-S-02. Logging in changes `user`, and the root layout then shows the student screens. */
import { router } from 'expo-router'
import { useState } from 'react'
import { useSafeAreaInsets } from 'react-native-safe-area-context'
import { View } from 'react-native'

import { Button, Card, ErrorAlert, Field, PasswordField, Screen, SlowNote, Txt } from '../../components/ui'
import { useAuth } from '../../context/AuthContext'

export default function Login() {
  const { login } = useAuth()
  const insets = useSafeAreaInsets()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  async function submit() {
    setBusy(true)
    setError(null)
    try {
      await login(email.trim(), password)
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  return (
    <Screen>
      <View style={{ paddingTop: insets.top + 32, gap: 4 }}>
        <Txt size="title">intern&INTERN</Txt>
        <Txt colour="muted">Internships in India, matched to your skills.</Txt>
      </View>
      <Card title="Log in">
        <Field label="Email" value={email} onChangeText={setEmail} keyboardType="email-address" autoCapitalize="none" autoCorrect={false} autoComplete="email" />
        <PasswordField label="Password" value={password} onChangeText={setPassword} autoComplete="current-password" />
        <ErrorAlert error={error} />
        <SlowNote waiting={busy} />
        <Button title={busy ? 'Logging in…' : 'Log in'} busy={busy} disabled={!email.trim() || !password} onPress={submit} />
        <Button kind="link" title="Forgot password?" onPress={() => router.push('/forgot')} />
      </Card>
      <Button kind="secondary" title="Create an account" onPress={() => router.push('/register')} />
    </Screen>
  )
}
