/** The whole app: login state, which screens may be opened, and colours for the system's light or dark setting. */
import Constants from 'expo-constants'
import { DarkTheme, DefaultTheme, router, Stack, ThemeProvider } from 'expo-router'
import { StatusBar } from 'expo-status-bar'
import { useEffect } from 'react'
import { Linking } from 'react-native'
import { SafeAreaProvider } from 'react-native-safe-area-context'

import Frame from '../components/Frame'
import { Button, Message, Starting } from '../components/ui'
import { SITE_URL } from '../config'
import { AuthProvider, useAuth } from '../context/AuthContext'
import { useMetaOptions } from '../hooks/useMetaOptions'
import { useTheme } from '../theme'

const BUILD = Constants.expoConfig?.android?.versionCode ?? 1
const RETRY_MS = 10000

// A screen opened from a link has nothing to go back to, so Back then goes to the first screen.
const goBack = () => (router.canGoBack() ? router.back() : router.replace('/'))

/** Every screen gets the glass header. The tabs and the log-in page draw their own top. */
const frame = ({ children, route, options }) => {
  if (route.name === '(tabs)') return children
  return <Frame title={options.title} onBack={route.name === '(auth)/login' ? undefined : goBack}>{children}</Frame>
}

function Screens() {
  const { user, status, restore } = useAuth()
  // A failed request leaves this empty, so it never blocks the app. It is repeated until the minimum build is known.
  const { data: options, error: optionsError, reload } = useMetaOptions()
  useEffect(() => {
    if (!optionsError) return
    const timer = setTimeout(reload, RETRY_MS)
    return () => clearTimeout(timer)
  }, [optionsError, reload])
  const { c } = useTheme()

  if ((options?.min_android_build ?? 0) > BUILD) {
    const download = options.android_download_url
    return <Frame><Message title="Please update the app" message="This version is too old to work with the server. Install the latest version to continue."
      action={<Button title={download ? 'Download the update' : 'Open the website'} onPress={() => Linking.openURL(download || SITE_URL)} />} /></Frame>
  }
  if (status === 'checking') return <Frame><Starting label="Signing you in…" /></Frame>
  if (status === 'offline') {
    return <Frame><Message title="Can’t reach the server" message="You are still logged in. Check your connection and try again."
      action={<Button title="Try again" onPress={restore} />} /></Frame>
  }
  return (
    <Stack screenLayout={frame} screenOptions={{ headerShown: false, contentStyle: { backgroundColor: c.page } }}>
      <Stack.Protected guard={Boolean(user)}>
        <Stack.Screen name="(tabs)" options={{ title: 'Home' }} />
        <Stack.Screen name="internship/[id]" options={{ title: 'Internship' }} />
        <Stack.Screen name="saved" options={{ title: 'Saved internships' }} />
        <Stack.Screen name="profile/education" options={{ title: 'Education' }} />
        <Stack.Screen name="profile/skills" options={{ title: 'Skills' }} />
        <Stack.Screen name="profile/preferences" options={{ title: 'Interests and preferences' }} />
        <Stack.Screen name="profile/resume" options={{ title: 'Resume' }} />
        <Stack.Screen name="profile/account" options={{ title: 'Account' }} />
      </Stack.Protected>
      <Stack.Protected guard={!user}>
        <Stack.Screen name="(auth)/login" options={{ title: 'Log in' }} />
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
