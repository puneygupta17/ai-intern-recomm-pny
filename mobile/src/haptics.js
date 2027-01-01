/**
 * Short touches of the vibration motor that confirm what the student did. They follow the phone's own "touch feedback"
 * setting and need no permission (VIBRATE, which the library asks for, is blocked in app.json).
 * A phone that cannot do one simply stays still.
 */
import { AndroidHaptics, performAndroidHapticsAsync } from 'expo-haptics'

const play = (type) => { performAndroidHapticsAsync(type).catch(() => {}) }

/** A small change: saved, or a sheet let go far enough to close. */
export const tick = () => play(AndroidHaptics.Context_Click)
/** Something important worked: an application was sent. */
export const success = () => play(AndroidHaptics.Confirm)
/** Something was refused. */
export const refused = () => play(AndroidHaptics.Reject)
