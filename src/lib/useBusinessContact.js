import { useEffect, useState } from 'react'
import { apiUrl } from './apiUrl.js'
// Approved questionnaire contacts remain the fallback until an administrator saves replacements.
const approved = { email: 'kimssafaris86@gmail.com', phone: '+254725841404' }
export default function useBusinessContact() {
  const [contact, setContact] = useState(approved)
  useEffect(() => {
    const controller = new AbortController()
    const timeout = setTimeout(() => controller.abort(), 12000)
    async function load() {
      try {
        const response = await fetch(apiUrl('/api/site/contact'), { signal: controller.signal })
        if (!response.ok) return
        const data = await response.json()
        if (!controller.signal.aborted) setContact({ email: typeof data.email === 'string' && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(data.email) ? data.email : approved.email, phone: typeof data.phone === 'string' && /^\+[0-9]{8,15}$/.test(data.phone) ? data.phone : approved.phone })
      } catch { /* Preserve approved contacts when the optional saved override cannot be read. */ }
    }
    load()
    return () => { clearTimeout(timeout); controller.abort() }
  }, [])
  return contact
}
