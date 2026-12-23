/* Runs before the first paint, so a dark-mode visitor never sees a white flash. It sets <html data-theme>
   from the saved choice, or from the device setting when there is none. It is a separate file because the
   production Content-Security-Policy (nginx.conf) blocks inline scripts. The key matches src/hooks/useTheme.js. */
(function () {
  var saved = null
  try { saved = localStorage.getItem('irs.theme') } catch { /* storage blocked: use the device setting */ }
  var dark = saved ? saved === 'dark' : window.matchMedia('(prefers-color-scheme: dark)').matches
  document.documentElement.dataset.theme = dark ? 'dark' : 'light'
})()
