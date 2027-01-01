import { useEffect, useRef, useState } from 'react'
import adminRequest from './lib/adminRequest.js'
import useAdminData from './lib/useAdminData.js'
import { kenyaTime, label, travelDate } from './lib/adminFormat.js'
import { paymentTestingEnabled } from './lib/paymentMode.js'
import AdminPaymentQuote from './AdminPaymentQuote.jsx'
import AdminAuditHistory from './AdminAuditHistory.jsx'
import { matchesRecord } from './lib/adminRecords.js'

const settings = {
  booking: { path: 'bookings', list: 'bookings', singular: 'booking', title: 'Bookings & enquiries',
    statuses: ['pending', 'confirmed', 'cancelled'] },
  enquiry: { path: 'vehicle-enquiries', list: 'enquiries', singular: 'enquiry', title: 'Transfer requests',
    statuses: ['pending', 'contacted', 'confirmed', 'completed', 'cancelled'] },
}

export default function AdminRecordManager({ kind, initialId = null }) {
  const config = settings[kind]
  const booking = kind === 'booking'
  const [revision, setRevision] = useState(0)
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('')
  const [selectedId, setSelectedId] = useState(initialId)
  const [choices, setChoices] = useState({})
  const [confirmation, setConfirmation] = useState(null)
  const [saving, setSaving] = useState(false)
  const saveLock = useRef(false)
  const detailHeading = useRef(null)
  const detailTriggers = useRef(new Map())
  const [message, setMessage] = useState('')
  const [saveError, setSaveError] = useState('')
  const { data, loading, error } = useAdminData(`/api/admin/${config.path}`, revision)
  const records = Array.isArray(data?.[config.list]) ? data[config.list] : []
  const invalid = !loading && !error && (!Array.isArray(data?.[config.list]) || records.some((record) =>
    !Number.isInteger(record?.id) || !config.statuses.includes(record.status)))
  const visible = records.filter((record) => matchesRecord(record, query, filter))
  const selected = records.find((record) => record.id === selectedId)
  useEffect(() => {
    if (selectedId !== null && !loading) detailHeading.current?.focus()
  }, [selectedId, loading])

  function refresh() {
    setConfirmation(null)
    setChoices({})
    setSaveError('')
    setMessage('')
    setRevision((value) => value + 1)
  }

  async function saveStatus() {
    if (saveLock.current || !confirmation) return
    saveLock.current = true
    setSaving(true)
    setSaveError('')
    setMessage('')
    const { id, status } = confirmation
    try {
      const result = await adminRequest(`/api/admin/${config.path}/${id}/status`, {
        method: 'PATCH', body: JSON.stringify({ status }),
      })
      const updated = result?.[config.singular]
      if (updated?.id !== id || updated.status !== status) {
        throw new Error('Unexpected save response. Refresh records to check the saved status.')
      }
      setChoices({})
      setConfirmation(null)
      setRevision((value) => value + 1)
      setMessage(`${label(config.singular)} #${id} saved as ${label(status)}.`)
    } catch (err) {
      setSaveError(err instanceof TypeError
        ? 'Connection interrupted. Refresh records to check whether the status was saved before retrying.' : err.message)
      setConfirmation(null)
    } finally {
      saveLock.current = false
      setSaving(false)
    }
  }

  return (
    <div className="admin-records">
      <div className="admin-page-heading">
        <div><p className="request-eyebrow">{booking ? "Safari bookings" : "Fleet & transfers"}</p><h2>{config.title}</h2><p>Review requests, follow up and keep a clear status history.</p></div>
        <button type="button" onClick={refresh} disabled={loading || saving}>Refresh records</button>
      </div>
      <div className="admin-filters">
        <div className="admin-field">
          <label htmlFor={`${kind}-search`}>Search {booking ? 'bookings' : 'enquiries'}</label>
          <input id={`${kind}-search`} type="search" value={query} onChange={(event) => setQuery(event.target.value)}
            placeholder="Name, email, phone or ID" disabled={saving} />
        </div>
        <div className="admin-field">
          <label htmlFor={`${kind}-filter`}>Status</label>
          <select id={`${kind}-filter`} value={filter} onChange={(event) => setFilter(event.target.value)} disabled={saving}>
            <option value="">All statuses</option>
            {config.statuses.map((status) => <option key={status} value={status}>{label(status)}</option>)}
          </select>
        </div>
      </div>
      {loading && <p role="status">Loading records…</p>}
      {(error || invalid) && <p role="alert">{error || 'Unexpected records response. Refresh to try again.'}</p>}
      {saveError && <p role="alert">{saveError}</p>}
      {message && <p role="status">{message}</p>}
      {!loading && !error && !invalid && (
        <>
          <p className="admin-result-count">{visible.length} of {records.length} records</p>
          <div className="request-workspace">
          <section className="request-queue" aria-label="Request list">
            <div className="request-queue-heading"><h3>Latest requests</h3><span>Newest first</span></div>
            {visible.length === 0 ? <p className="request-empty">{records.length === 0 ? 'No records yet.' : 'No records match your search and status filter.'}</p> : (
              <ul className="request-list">{visible.map((record) => (
                <li key={record.id}>
                  <button type="button" className={`request-queue-item${selectedId === record.id ? ' is-selected' : ''}`}
                    aria-label={`View ${config.singular} #${record.id}`} aria-pressed={selectedId === record.id} disabled={saving}
                    ref={(node) => { if (node) detailTriggers.current.set(record.id, node); else detailTriggers.current.delete(record.id) }}
                    onClick={() => { setSelectedId(record.id); setConfirmation(null); setSaveError('') }}>
                    <span className="request-row"><span className="request-reference">#{record.id}</span><span className={`admin-status admin-status-${record.status}`}>{label(record.status)}</span></span>
                    <strong>{record.customer_name}</strong>
                    <span className="request-route">{booking ? record.safari_name || 'Experience unavailable' : `${record.pickup_location} → ${record.destination}`}</span>
                    <span className="request-meta">{booking ? travelDate(record.travel_date) : kenyaTime(record.pickup_datetime)}</span>
                    <span className="request-meta">{booking ? `${record.number_of_guests} guests` : `${record.passengers} passengers · ${label(record.vehicle)}`}</span>
                  </button>
                </li>
              ))}</ul>
            )}
          </section>
          {!selected && <div className="request-placeholder"><h3>Select a request</h3><p>Customer details, status controls and activity history appear here.</p></div>}
          {selected && (
            <div className="admin-record-detail" role="region" aria-labelledby={`${kind}-detail-title`}>
              <div className="admin-page-heading"><h3 ref={detailHeading} tabIndex={-1} id={`${kind}-detail-title`}>{label(config.singular)} #{selected.id}</h3>
                <button type="button" disabled={saving} onClick={() => { detailTriggers.current.get(selectedId)?.focus(); setSelectedId(null); setConfirmation(null) }}>Close details</button></div>
              <dl className="admin-detail-grid">
                <div><dt>Customer</dt><dd>{selected.customer_name}</dd></div>
                <div><dt>Email</dt><dd>{selected.email || 'Not provided'}</dd></div>
                <div><dt>Phone</dt><dd>{selected.phone}</dd></div>
                <div><dt>Follow up</dt><dd>
                  {/^[+0-9 ()-]+$/.test(selected.phone || '') && <a href={`tel:${selected.phone.replace(/[^+0-9]/g, '')}`}>Call customer</a>}
                  {' '}{selected.email && <a href={`mailto:${encodeURIComponent(selected.email)}`}>Email customer</a>}
                </dd></div>
                <div><dt>Received</dt><dd>{kenyaTime(selected.created_at)}</dd></div>
                {booking ? <>
                  <div><dt>Safari</dt><dd>{selected.safari_name || 'Experience unavailable'}</dd></div>
                  <div><dt>Travel date</dt><dd>{travelDate(selected.travel_date)}</dd></div>
                  <div><dt>Guests</dt><dd>{selected.number_of_guests}</dd></div>
                </> : <>
                  <div><dt>Requested vehicle</dt><dd>{label(selected.vehicle)}</dd></div>
                  <div><dt>Pickup location</dt><dd>{selected.pickup_location}</dd></div>
                  <div><dt>Destination</dt><dd>{selected.destination}</dd></div>
                  <div><dt>Pickup date and time</dt><dd>{kenyaTime(selected.pickup_datetime)}</dd></div>
                  <div><dt>Passengers</dt><dd>{selected.passengers}</dd></div>
                  <div className="admin-notes"><dt>Notes</dt><dd>{selected.notes || 'No notes provided'}</dd></div>
                </>}
                <div><dt>Current status</dt><dd>{label(selected.status)}</dd></div>
              </dl>
              {!booking && <p>Confirm vehicle availability, journey details and the quote with the customer. Mark Contacted after reaching out. Saving a status does not send a message.</p>}
              <form className="request-status-form" onSubmit={(event) => { event.preventDefault(); setConfirmation({ id: selected.id, status: choices[selected.id] || selected.status }) }}>
                <label htmlFor={`${kind}-new-status`}>New status</label>
                <select id={`${kind}-new-status`} value={choices[selected.id] || selected.status} disabled={saving}
                  onChange={(event) => { setChoices((current) => ({ ...current, [selected.id]: event.target.value })); setConfirmation(null) }}>
                  {config.statuses.map((status) => <option key={status} value={status}>{label(status)}</option>)}
                </select>
                <button type="submit" disabled={saving || !choices[selected.id] || choices[selected.id] === selected.status}>Review status change</button>
              </form>
              {confirmation && <div className="admin-confirmation" role="group" aria-label="Confirm status change">
                <p>Change {config.singular} #{confirmation.id} from {label(selected.status)} to {label(confirmation.status)}?</p>
                <button type="button" disabled={saving} onClick={saveStatus}>{saving ? 'Saving…' : 'Confirm change'}</button>
                <button type="button" disabled={saving} onClick={() => setConfirmation(null)}>Keep current status</button>
              </div>}
              {booking && paymentTestingEnabled && <AdminPaymentQuote key={selected.id} bookingId={selected.id} />}
              <AdminAuditHistory key={selected.id} path={`/api/admin/${config.path}/${selected.id}/history`} revision={revision} />
            </div>
          )}
          </div>
        </>
      )}
    </div>
  )
}
