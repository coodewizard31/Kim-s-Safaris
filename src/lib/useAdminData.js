import { useEffect, useState } from 'react'
import adminRequest from './adminRequest.js'

export default function useAdminData(path, revision = 0) {
  const [state, setState] = useState({ data: null, loading: true, error: '' })
  useEffect(() => {
    const controller = new AbortController()
    async function load() {
      setState({ data: null, loading: true, error: '' })
      try {
        const data = await adminRequest(path, { signal: controller.signal })
        if (!controller.signal.aborted) setState({ data, loading: false, error: '' })
      } catch (err) {
        if (!controller.signal.aborted) setState({ data: null, loading: false,
          error: err instanceof TypeError ? 'Unable to connect. Refresh to try again.' : err.message })
      }
    }
    load()
    return () => controller.abort()
  }, [path, revision])
  return state
}
