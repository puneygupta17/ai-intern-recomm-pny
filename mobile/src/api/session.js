/**
 * The login session. The access token (60 minutes) stays in memory. The refresh token is kept in the phone's
 * encrypted storage and is replaced every time it is used.
 */
import * as SecureStore from 'expo-secure-store'

import { clearPickedFiles } from '../files'
import { clearRecent } from '../recent'

const KEY = 'refresh_token'
let accessToken = null
let generation = 0

export const getAccessToken = () => accessToken

/** Goes up each time a session ends, so that work started for an ended session can tell. */
export const getGeneration = () => generation

/** An unreadable store (a damaged key, say) counts as logged out, so that the student can log in again. */
export async function getRefreshToken() {
  try {
    return await SecureStore.getItemAsync(KEY)
  } catch {
    return null
  }
}

export async function saveSession(data) {
  accessToken = data.access_token
  await SecureStore.setItemAsync(KEY, data.refresh_token)
}

export async function clearSession() {
  generation += 1
  accessToken = null
  clearPickedFiles()
  clearRecent()
  try {
    await SecureStore.deleteItemAsync(KEY)
  } catch {
    // Logging out must still work. A leftover token is ended on the server, or expires by itself.
  }
}
