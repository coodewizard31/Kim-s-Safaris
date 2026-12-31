import { useEffect, useState } from 'react'
import { apiUrl } from './apiUrl.js'
export default function useExperiences() {
  const [safaris,setSafaris] = useState([])
  const [loading,setLoading] = useState(true)
  const [error,setError] = useState('')
  const [revision,setRevision] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort('timeout'), 20000)
    async function load() {
      try {
        const response = await fetch(apiUrl('/api/safaris/'),{signal:controller.signal})
        if (!response.ok) throw new Error('Unable to load experiences. Please try again.')
        const data = await response.json()
        if (!Array.isArray(data.safaris)) throw new Error('The experience response has an unexpected format.')
        setSafaris(data.safaris)
      } catch(err) {
        if (!controller.signal.aborted || controller.signal.reason === 'timeout') setError(controller.signal.reason === 'timeout' ? 'Experiences are taking longer to load. Please retry or contact Kim.' : err.message)
      } finally {
        clearTimeout(timer)
        if (!controller.signal.aborted || controller.signal.reason === 'timeout') setLoading(false)
      }
    }
    load()
    return () => { clearTimeout(timer); controller.abort() }
  },[revision])
  function retry(){setLoading(true);setError('');setRevision(n=>n+1)}
  return {safaris,loading,error,retry}
}
