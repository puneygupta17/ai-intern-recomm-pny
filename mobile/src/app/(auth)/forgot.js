/** Ask for a reset link by e-mail. The link opens the website, where the new password is set. */
import { useState } from 'react'

import api from '../../api/client'
import { Alert, Button, Card, ErrorAlert, Field, Screen, SlowNote, Txt } from '../../components/ui'

export default function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [message, setMessage] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  async function submit() {
    setBusy(true)
    setError(null)
    try {
      const { data } = await api.post('/auth/forgot-password', { email: email.trim() })
      setMessage(data.message)
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Screen>
      <Card>
        <Txt size="small" colour="muted">We will e-mail you a link. Set the new password on the page it opens, then log in here.</Txt>
        <Field label="Email" value={email} onChangeText={setEmail} keyboardType="email-address" autoCapitalize="none" autoCorrect={false} autoComplete="email" />
        <Alert kind="success">{message}</Alert>
        <ErrorAlert error={error} />
        <SlowNote waiting={busy} />
        <Button title={busy ? 'Sending…' : 'Send reset link'} busy={busy} disabled={!email.trim()} onPress={submit} />
      </Card>
    </Screen>
  )
}
