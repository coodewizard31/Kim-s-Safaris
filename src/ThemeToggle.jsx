import { useEffect, useState } from 'react'
import { applyTheme, readThemePreference, saveThemePreference, themeStorageKey } from './lib/theme.js'

function initialPreference() {
  try { return readThemePreference(window.localStorage) } catch { return 'system' }
}

export default function ThemeToggle() {
  const [preference, setPreference] = useState(initialPreference)

  useEffect(() => {
    const media = window.matchMedia('(prefers-color-scheme: dark)')
    const update = () => applyTheme(preference, media.matches)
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

  function changeTheme(event) {
    const next = event.target.value
    setPreference(next)
    applyTheme(next, window.matchMedia('(prefers-color-scheme: dark)').matches)
    try { saveThemePreference(window.localStorage, next) } catch { /* Storage access is optional. */ }
  }

  return (
    <div className="appearance-bar">
      <label htmlFor="site-theme">Appearance</label>
      <select id="site-theme" value={preference} onChange={changeTheme}>
        <option value="system">Device theme</option>
        <option value="light">Light</option>
        <option value="dark">Dark</option>
      </select>
    </div>
  )
}
