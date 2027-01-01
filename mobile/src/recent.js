/**
 * The last internships this student opened, newest first. Kept only on this phone, in its encrypted storage, and
 * deleted when the session ends (api/session.js), so the next person to log in does not see them.
 */
import * as SecureStore from 'expo-secure-store'
import { useSyncExternalStore } from 'react'

const KEY = 'recently_viewed'
const MAX = 5
const NONE = []
let items = null // null until the store has been read
let reading = null
const listeners = new Set()

function show(next) {
  items = next
  listeners.forEach((listener) => listener())
}

function read() {
  reading ??= SecureStore.getItemAsync(KEY).then((text) => JSON.parse(text) ?? [], () => []).catch(() => [])
    .then((stored) => { if (!items) show(stored) })
  return reading
}

/** A convenience only, so a failing store is ignored. */
async function change(update) {
  await read()
  show(update(items))
  await SecureStore.setItemAsync(KEY, JSON.stringify(items)).catch(() => {})
}

export const addRecent = ({ id, title, company, category }) =>
  change((list) => [{ id, title: title.slice(0, 100), company: company.name.slice(0, 60), category: category?.name }, ...list.filter((x) => x.id !== id)].slice(0, MAX))

export const removeRecent = (id) => change((list) => list.filter((x) => x.id !== id))

export async function clearRecent() {
  show([])
  await SecureStore.deleteItemAsync(KEY).catch(() => {})
}

function subscribe(listener) {
  listeners.add(listener)
  read()
  return () => listeners.delete(listener)
}
export const useRecent = () => useSyncExternalStore(subscribe, () => items ?? NONE)
