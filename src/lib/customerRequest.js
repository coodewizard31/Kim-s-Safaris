import { apiUrl } from './apiUrl.js'

export function kenyaDate(now = new Date()) {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Africa/Nairobi', year: 'numeric', month: '2-digit', day: '2-digit' }).format(now)
}

export function enquiryPayload(form) {
  const values = Object.fromEntries(form)
  return { ...values, passengers: Number(values.passengers),
    pickup_datetime: `${values.pickup_datetime}:00+03:00` }
}

function uncertainReceipt(message) {
  const error = new Error(message)
  error.receiptUncertain = true
  return error
}

export async function customerRequest(path, payload, idField, requestKey) {
  const uncertain = requestKey
    ? 'Receipt is uncertain. Retry with these same details to recover your reference, or contact Kim.'
    : null
  let response
  try {
    response = await fetch(apiUrl(`/api/${path}/`), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...(requestKey && { 'Idempotency-Key': requestKey }) },
      body: JSON.stringify(payload),
    })
  } catch {
    throw uncertainReceipt(uncertain ?? 'Connection interrupted. Your request might have been received. Contact Kim before submitting again to avoid a duplicate.')
  }
  let data
  try { data = await response.json() } catch {
    throw uncertainReceipt(uncertain ?? 'Unable to confirm receipt. Contact Kim before submitting again to avoid a duplicate.')
  }
  if (!response.ok) {
    if (response.status === 422) {
      const labels = { email: 'email address', phone: 'phone number', travel_date: 'travel date', customer_name: 'name', number_of_guests: 'number of guests', pickup_datetime: 'pickup date and time', passengers: 'number of passengers', pickup_location: 'pickup location', destination: 'destination', vehicle: 'preferred vehicle', notes: 'journey details', safari_package_id: 'experience' }
      const fields = [...new Set((Array.isArray(data.detail) ? data.detail : []).map((item) => labels[item.loc?.at(-1)]).filter(Boolean))]
      throw new Error(`Check your details${fields.length ? `: ${fields.join(', ')}` : ''}. Correct these fields and review your request again.`)
    }
    if (response.status === 409) throw uncertainReceipt('This reference belongs to a request with different details. Contact Kim to confirm receipt.')
    if (response.status === 404) throw new Error('This experience is unavailable. Close this form and choose another experience.')
    if (response.status === 400) throw new Error('Check your travel date in Kenya time and review your request again.')
    throw uncertainReceipt(uncertain ?? 'Unable to confirm receipt. Your details are still in the form. Contact Kim before submitting again.')
  }
  if (!Number.isInteger(data?.[idField]) || data[idField] < 1 || data.status !== 'pending') {
    throw uncertainReceipt(uncertain ?? 'Unexpected confirmation. Contact Kim before submitting again to avoid a duplicate.')
  }
  return data
}
