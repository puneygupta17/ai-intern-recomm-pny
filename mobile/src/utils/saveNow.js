/**
 * Save or unsave, shown at once: `show(saved)` runs before the server answers and is undone if it refuses.
 * It runs again after the answer, because a reload in between may have brought back the old value.
 */
import { setSaved } from './internships'

const sending = new Set() // a second tap while the first is on its way is ignored

export async function saveNow({ id, saved }, source, show) {
  if (sending.has(id)) return
  sending.add(id)
  show(!saved)
  try {
    await setSaved(id, !saved, source)
    show(!saved)
  } catch (error) {
    show(saved)
    throw error
  } finally {
    sending.delete(id)
  }
}
