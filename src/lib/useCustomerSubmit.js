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
      if (lastAttempt.current?.uncertain && lastAttempt.current.details !== details) {
        throw new Error('Your earlier request might have been received. Restore the original details to retry, or contact Kim before sending changed details.')
      }
      if (lastAttempt.current?.details !== details) {
        lastAttempt.current = { details, key: window.crypto.randomUUID() }
      }
      setResult(await customerRequest(path, payload, idField, lastAttempt.current.key))
    }
    catch (err) {
      if (err.receiptUncertain && lastAttempt.current) lastAttempt.current.uncertain = true
      setError(err.message)
    }
    finally { lock.current = false; setBusy(false) }
  }
  return { busy, error, result, submit }
}
