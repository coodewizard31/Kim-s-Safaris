import { useEffect, useState } from 'react'
import { applyTheme, readThemePreference, saveThemePreference, themeStorageKey, resolveTheme } from './lib/theme.js'

function initialPreference() {
  try { return readThemePreference(window.localStorage) } catch { return 'system' }
}

export default function ThemeToggle() {
  const [preference, setPreference] = useState(initialPreference)

  const [prefersDark, setPrefersDark] = useState(() => window.matchMedia('(prefers-color-scheme: dark)').matches)
  const dark = resolveTheme(preference, prefersDark) === 'dark'

  useEffect(() => {
    const media = window.matchMedia('(prefers-color-scheme: dark)')
    const update = () => { setPrefersDark(media.matches); applyTheme(preference, media.matches) }
    const sync = (event) => {
      if (event.key === themeStorageKey || event.key === null) setPreference(initialPreference())
    }
    update()
    media.addEventListener('change', update)
    window.addEventListener('storage', sync)
    return () => {
      media.removeEventListener('change', update)
      window.removeEventListener('storage', sync)
    }
  }, [preference])

  function changeTheme() {
    const next = dark ? 'light' : 'dark'
    setPreference(next)
    applyTheme(next, window.matchMedia('(prefers-color-scheme: dark)').matches)
    try { saveThemePreference(window.localStorage, next) } catch { /* Storage access is optional. */ }
  }

  return (
    <div className="appearance-bar">
      <button className="theme-toggle" type="button" onClick={changeTheme}
        aria-label="Dark mode" aria-pressed={dark}
        title={dark ? 'Dark mode is on. Switch to light mode' : 'Light mode is on. Switch to dark mode'}>
        <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true" focusable="false">
          {dark ? <path d="M20.5 14A9 9 0 0 1 10 3.5 9 9 0 1 0 20.5 14Z" /> : <><circle cx="12" cy="12" r="4" /><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5" /></>}
        </svg>
      </button>
    </div>
  )
}
