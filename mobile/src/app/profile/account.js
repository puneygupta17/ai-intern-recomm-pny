/** The privacy policy, and FR-S-17: permanent deletion after the password is confirmed (everything is removed, OI-2). */
import * as WebBrowser from 'expo-web-browser'
import { useRef, useState } from 'react'

import api from '../../api/client'
import { Button, Card, ErrorAlert, PasswordField, Row, Screen, Txt } from '../../components/ui'
import { SITE_URL } from '../../config'
import { useAuth } from '../../context/AuthContext'

export default function Account() {
  const { logout } = useAuth()
  const [open, setOpen] = useState(false)
  const [password, setPassword] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const sending = useRef(false)

  async function deleteAccount() {
    if (sending.current) return
    sending.current = true
    setBusy(true)
    setError(null)
    try {
      await api.post('/students/me/delete-account', { password })
      await logout({ onServer: false }) // its sessions were deleted with it; the app returns to the log-in screen
    } catch (err) {
      setError(err)
      setBusy(false)
      sending.current = false
    }
  }

  function close() {
    setOpen(false)
    setPassword('')
    setError(null)
  }

  return (
    <Screen>
      <Card title="Privacy">
        <Txt size="small" colour="muted">What we store about you, and how it is used.</Txt>
        <Button kind="secondary" title="Read the privacy page" onPress={() => WebBrowser.openBrowserAsync(`${SITE_URL}/privacy`)} />
      </Card>
      <Card title="Delete account">
        <Txt size="small" colour="muted">Deleting your account permanently removes your profile, resume, applications and activity.</Txt>
        {!open ? <Button kind="secondary" title="Delete my account" onPress={() => setOpen(true)} /> : (
          <>
            <Txt size="small" bold>This cannot be undone. Enter your password to confirm.</Txt>
            <PasswordField label="Password" autoComplete="current-password" value={password} onChangeText={setPassword} editable={!busy} />
            <ErrorAlert error={error} />
            <Row>
              <Button kind="secondary" title="Cancel" style={{ flex: 1 }} disabled={busy} onPress={close} />
              <Button kind="danger" title={busy ? 'Deleting…' : 'Delete permanently'} style={{ flex: 1 }} busy={busy} disabled={!password} onPress={deleteAccount} />
            </Row>
          </>
        )}
      </Card>
    </Screen>
  )
}
