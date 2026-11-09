export const themeStorageKey = 'kims-safaris-theme'

export function readThemePreference(storage) {
  try {
    const value = storage.getItem(themeStorageKey)
    return value === 'light' || value === 'dark' ? value : 'system'
  } catch {
    return 'system'
  }
}

export function resolveTheme(preference, prefersDark) {
  return preference === 'system' ? (prefersDark ? 'dark' : 'light') : preference
}

export function applyTheme(preference, prefersDark, root = document.documentElement) {
  const mode = resolveTheme(preference, prefersDark)
  root.dataset.theme = mode
  root.style.colorScheme = mode
}

export function saveThemePreference(storage, preference) {
  try {
    if (preference === 'system') storage.removeItem(themeStorageKey)
    else storage.setItem(themeStorageKey, preference)
  } catch { /* Keep the selected appearance for this page when storage is unavailable. */ }
}
