/**
 * Every link that opens the app from outside passes through here (expo-router). Its query is dropped: only the
 * app's own navigation may say where a view came from, or any web page could record one as a recommendation.
 */
export function redirectSystemPath({ path }) {
  return path.split(/[?#]/)[0]
}
