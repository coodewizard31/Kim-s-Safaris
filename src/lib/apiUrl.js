export function apiUrl(path, origin = import.meta.env?.VITE_API_ORIGIN || '') {
  if (!path.startsWith('/api/')) throw new Error('Invalid API request path.')
  if (!origin) return path
  const url = new URL(origin)
  if (url.protocol !== 'https:' || url.origin !== origin || url.username || url.password) {
    throw new Error('API connection settings are invalid.')
  }
  return origin + path.slice(4)
}
