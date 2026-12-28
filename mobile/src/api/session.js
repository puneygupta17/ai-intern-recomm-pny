/**
 * The login session. The access token (60 minutes) stays in memory. The refresh token is kept in the phone's
 * encrypted storage and is replaced every time it is used.
 */
import * as SecureStore from 'expo-secure-store'

const KEY = 'refresh_token'
let accessToken = null

export const getAccessToken = () => accessToken
export const getRefreshToken = () => SecureStore.getItemAsync(KEY)

export async function saveSession(data) {
  accessToken = data.access_token
  await SecureStore.setItemAsync(KEY, data.refresh_token)
}

export async function clearSession() {
  accessToken = null
  await SecureStore.deleteItemAsync(KEY)
}
