// Apply the saved preference before the app renders, including when storage is blocked.
;(function () {
  let preference = 'system'
  try {
    const saved = localStorage.getItem('kims-safaris-theme')
    if (saved === 'light' || saved === 'dark') preference = saved
  } catch { /* Device preference still works without storage access. */ }
  const dark = preference === 'dark' || (preference === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches)
  document.documentElement.dataset.theme = dark ? 'dark' : 'light'
  document.documentElement.style.colorScheme = dark ? 'dark' : 'light'
})()
