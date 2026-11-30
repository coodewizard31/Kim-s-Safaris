import { useRef, useState } from 'react'
import { customerRequest } from './customerRequest.js'

export default function useCustomerSubmit(path, idField) {
  const lock = useRef(false)
  const lastAttempt = useRef(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)
  async function submit(payload) {
    if (lock.current) return
    lock.current = true
    setBusy(true)
    setError('')
    try {
      const details = JSON.stringify(payload)
      if (lastAttempt.current?.details !== details) {
        lastAttempt.current = { details, key: window.crypto.randomUUID() }
      }
      setResult(await customerRequest(path, payload, idField, lastAttempt.current.key))
    }
    catch (err) { setError(err.message) }
    finally { lock.current = false; setBusy(false) }
  }
  return { busy, error, result, submit }
}
