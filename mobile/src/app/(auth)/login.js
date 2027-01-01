/** FR-S-02. Logging in changes `user`, and the root layout then shows the student screens. */
import { router } from 'expo-router'
import { useState } from 'react'
import { View } from 'react-native'

import Logo from '../../components/Logo'
import { Button, Card, ErrorAlert, Field, PageTitle, PasswordField, Screen, SlowNote } from '../../components/ui'
import { useAuth } from '../../context/AuthContext'

export default function Login() {
  const { login } = useAuth()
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
      <View style={{ paddingTop: 16, gap: 24 }}>
        <Logo />
        <PageTitle title="Find internships in India, and see why they fit you." />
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
