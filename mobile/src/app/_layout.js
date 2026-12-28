/** The whole app: login state, which screens may be opened, and colours for the system's light or dark setting. */
import Constants from 'expo-constants'
import { DarkTheme, DefaultTheme, Stack, ThemeProvider } from 'expo-router'
import { StatusBar } from 'expo-status-bar'
import { Linking } from 'react-native'
import { SafeAreaProvider } from 'react-native-safe-area-context'

import { Button, Loading, Message } from '../components/ui'
import { SITE_URL } from '../config'
import { AuthProvider, useAuth } from '../context/AuthContext'
import { useMetaOptions } from '../hooks/useMetaOptions'
import { useTheme } from '../theme'

const BUILD = Constants.expoConfig?.android?.versionCode ?? 1

function Screens() {
  const { user, status, restore } = useAuth()
  const { data: options } = useMetaOptions() // a failed request leaves this empty, so it never blocks the app
  const { c } = useTheme()

  if ((options?.min_android_build ?? 0) > BUILD) {
    return <Message title="Please update the app" message="This version is too old to work with the server. Install the latest version to continue."
      action={<Button title="Open the website" onPress={() => Linking.openURL(SITE_URL)} />} />
  }
  if (status === 'checking') return <Loading label="Signing you in…" />
  if (status === 'offline') {
    return <Message title="Can’t reach the server" message="You are still logged in. Check your connection and try again."
      action={<Button title="Try again" onPress={restore} />} />
  }
  return (
    <Stack screenOptions={{ headerBackButtonDisplayMode: 'minimal', headerTintColor: c.link, headerTitleStyle: { color: c.text }, contentStyle: { backgroundColor: c.page } }}>
      <Stack.Protected guard={Boolean(user)}>
        <Stack.Screen name="(tabs)" options={{ headerShown: false, title: 'Back' }} />
        <Stack.Screen name="internship/[id]" options={{ title: 'Internship' }} />
        <Stack.Screen name="saved" options={{ title: 'Saved internships' }} />
        <Stack.Screen name="profile/education" options={{ title: 'Education' }} />
        <Stack.Screen name="profile/skills" options={{ title: 'Skills' }} />
        <Stack.Screen name="profile/preferences" options={{ title: 'Interests and preferences' }} />
        <Stack.Screen name="profile/resume" options={{ title: 'Resume' }} />
        <Stack.Screen name="profile/account" options={{ title: 'Account' }} />
      </Stack.Protected>
      <Stack.Protected guard={!user}>
        <Stack.Screen name="(auth)/login" options={{ headerShown: false, title: 'Log in' }} />
        <Stack.Screen name="(auth)/register" options={{ title: 'Create your account' }} />
        <Stack.Screen name="(auth)/forgot" options={{ title: 'Forgot password' }} />
      </Stack.Protected>
    </Stack>
  )
}

export default function RootLayout() {
  const { isDark, c } = useTheme()
  const base = isDark ? DarkTheme : DefaultTheme
  const theme = { ...base, colors: { ...base.colors, primary: c.link, background: c.page, card: c.surface, text: c.text, border: c.line } }
  return (
    <SafeAreaProvider>
      <ThemeProvider value={theme}>
        <StatusBar style="auto" />
        <AuthProvider><Screens /></AuthProvider>
      </ThemeProvider>
    </SafeAreaProvider>
  )
}
