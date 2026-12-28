/** FR-S-01, students only: recruiters register on the website. */
import { useState } from 'react'
import { Linking } from 'react-native'

import { Button, Card, ErrorAlert, Field, PasswordField, Screen, SlowNote, Txt } from '../../components/ui'
import { SITE_URL } from '../../config'
import { useAuth } from '../../context/AuthContext'

export default function Register() {
  const { register } = useAuth()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const tooShort = password.length > 0 && password.length < 8

  async function submit() {
    setBusy(true)
    setError(null)
    try {
      await register({ full_name: name.trim(), email: email.trim(), password })
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  return (
    <Screen>
      <Txt colour="muted">For students, and for internships in India only. Recruiters, please use the website.</Txt>
      <Card>
        <Field label="Full name" value={name} onChangeText={setName} maxLength={100} autoComplete="name" />
        <Field label="Email" value={email} onChangeText={setEmail} keyboardType="email-address" autoCapitalize="none" autoCorrect={false} autoComplete="email" />
        <PasswordField label="Password" value={password} onChangeText={setPassword} autoComplete="new-password" hint="At least 8 characters." invalid={tooShort} />
        <ErrorAlert error={error} />
        <SlowNote waiting={busy} />
        <Button title={busy ? 'Creating account…' : 'Create account'} busy={busy}
          disabled={name.trim().length < 2 || !email.trim() || password.length < 8} onPress={submit} />
        <Button kind="link" title="How we use your data (privacy)" accessibilityRole="link" onPress={() => Linking.openURL(`${SITE_URL}/privacy`)} />
      </Card>
    </Screen>
  )
}
