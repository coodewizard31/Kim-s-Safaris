import { supabase } from './supabase.js'
import { apiUrl } from './apiUrl.js'

async function adminRequest(path, options = {}) {
  const { data, error } = await supabase.auth.getSession()

  if (error || !data.session) {
    throw new Error('Your session has expired. Sign out and sign in again.')
  }

  const response = await fetch(apiUrl(path), {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
      Authorization: `Bearer ${data.session.access_token}`,
    },
  })

  const result = await response.json().catch(() => null)

  if (!response.ok) {
    if (typeof result?.detail === 'string') {
      throw new Error(result.detail)
    }

    if (Array.isArray(result?.detail)) {
      const messages = result.detail.map((issue) => {
        const field = issue.loc?.slice(1).join('.') || 'Entry'
        return `${field}: ${issue.msg}`
      })

      throw new Error(messages.join(' '))
    }

    throw new Error('Unable to complete the request.')
  }

  return result
}

export default adminRequest
