/** Stand-ins for phone features: encrypted storage kept in memory, fixed screen insets, and motion turned off. */
jest.mock('expo-secure-store', () => {
  const store = new Map()
  return {
    getItemAsync: jest.fn(async (key) => store.get(key) ?? null),
    setItemAsync: jest.fn(async (key, value) => void store.set(key, value)),
    deleteItemAsync: jest.fn(async (key) => void store.delete(key)),
  }
})

jest.mock('react-native-safe-area-context', () => require('react-native-safe-area-context/jest/mock').default)

jest.mock('expo-haptics', () => ({ AndroidHaptics: { Context_Click: 'context-click', Confirm: 'confirm', Reject: 'reject' }, performAndroidHapticsAsync: jest.fn(async () => {}) }))

jest.mock('expo-file-system', () => ({
  Paths: { cache: 'file:///cache' },
  File: jest.fn(function () { this.delete = jest.fn() }),
  Directory: jest.fn(function () { this.exists = false }),
}))

// The still versions: a running animation would update components after a test has finished.
jest.spyOn(require('react-native').AccessibilityInfo, 'isReduceMotionEnabled').mockResolvedValue(true)
