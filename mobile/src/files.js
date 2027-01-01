/**
 * The resume picker copies the chosen PDF into the app's cache (the "DocumentPicker" folder), where it would
 * stay after logging out or deleting the account. Nothing here may stop the action that called it.
 */
import { Directory, File, Paths } from 'expo-file-system'

/** Delete one picked file, once it has been sent. */
export function deletePickedFile(uri) {
  try {
    new File(uri).delete()
  } catch {
    // Already gone. The folder is cleared again when the session ends.
  }
}

/** Delete every picked file, for example one left over when the app was closed during an upload. */
export function clearPickedFiles() {
  try {
    const folder = new Directory(Paths.cache, 'DocumentPicker')
    if (folder.exists) folder.delete()
  } catch {
    // Android also empties the cache when space runs low.
  }
}
