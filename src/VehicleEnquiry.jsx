import { useEffect, useRef, useState } from 'react'
import { enquiryPayload, kenyaDate } from './lib/customerRequest.js'
import useCustomerSubmit from './lib/useCustomerSubmit.js'
import { vehicleOptions } from './lib/vehicles.js'

const reviewLabels = { vehicle: 'Preferred vehicle', pickup_location: 'Pickup location', destination: 'Destination', pickup_datetime: 'Pickup date and time (EAT)', passengers: 'Passengers', customer_name: 'Name', phone: 'Phone', email: 'Email', notes: 'Journey details' }
const vehicleLabels = Object.fromEntries(vehicleOptions.map(({ id, name }) => [id, name]))
function reviewValue(key, value) {
  if (key === 'vehicle') return vehicleLabels[value]
  if (key === 'pickup_datetime') return new Intl.DateTimeFormat('en-KE', { timeZone: 'Africa/Nairobi', dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))
  return String(value)
}

function VehicleEnquiry({ embedded = false, selectedVehicle, onVehicleChange, selectRef, onLockedChange }) {
  const { busy, error, result, submit } = useCustomerSubmit('vehicle-enquiries', 'enquiry_id')
  const [review, setReview] = useState(null)
  const heading = useRef(null)
  const form = useRef(null)
  const previousReview = useRef(null)
  useEffect(() => {
    if (review || result) heading.current?.focus()
    else if (previousReview.current) form.current?.elements.vehicle.focus()
    previousReview.current = review
  }, [review, result])
  useEffect(() => { onLockedChange(Boolean(review || result)) }, [review, result, onLockedChange])
  return (
    <section
      className={`vehicle-enquiry${embedded ? " embedded-enquiry" : ""}${embedded && !review && !result ? " embedded-initial" : ""}`}
      id="vehicle-enquiry"
      aria-labelledby="vehicle-enquiry-title"
    >
      <p className="car-hire__eyebrow">Your transport enquiry</p>
      <h2 id="vehicle-enquiry-title" ref={heading} tabIndex={-1}>{result ? 'Enquiry received' : review ? 'Review your transport enquiry' : 'Request a transport quote'}</h2>

      <p>
        {result ? 'Keep your enquiry reference for follow-up.' : review ? 'Review your details, then send your enquiry for a quote.' : 'Share your journey details. Price and availability require confirmation before booking.'}
      </p>

      <ol className="enquiry-progress" aria-label="Enquiry progress"><li aria-current={!review && !result ? 'step' : undefined}>1. Journey details</li><li aria-current={review && !result ? 'step' : undefined}>2. Review & send</li><li aria-current={result ? 'step' : undefined}>3. Enquiry received</li></ol>
      {result ? <div className="transport-confirmation" role="status">
        <h3>Thank you. Your journey is with us.</h3>
        <p>Enquiry #{result.enquiry_id} received. Status: awaiting confirmation.</p>
        <p>{review.pickup_location} to {review.destination}, {reviewValue('pickup_datetime', review.pickup_datetime)} EAT. {review.passengers} passengers.</p>
        <p>Kim will contact you to confirm vehicle availability, your journey details, the quote and payment arrangements. Your vehicle is not yet reserved. No payment has been taken.</p>
        <p>Keep this reference when you <a href="/contact">contact Kim</a>.</p>
        <p>This page does not send a confirmation email.</p>
      </div> : <>
      <p>If you sent an enquiry and lost the confirmation, <a href="/contact">contact Kim</a> before sending another.</p>
      <form ref={form} hidden={Boolean(review)} aria-busy={busy} onSubmit={(event) => {
        event.preventDefault()
        const values = enquiryPayload(new FormData(event.currentTarget))
        if (new Date(values.pickup_datetime).getTime() <= Date.now()) {
          event.currentTarget.elements.pickup_datetime.setCustomValidity('Choose a future pickup time in Kenya.')
          event.currentTarget.reportValidity()
          return
        }
        setReview(values)
      }}>
      <fieldset disabled={busy}>
        <legend>1. Plan your journey</legend>
        <div className="enquiry-fields">
        <div className="enquiry-field enquiry-field--wide">
        <label htmlFor="vehicle">Preferred vehicle</label>
        <select aria-describedby="vehicle-preference-hint" id="vehicle" name="vehicle" ref={selectRef} required value={selectedVehicle} onChange={(event) => onVehicleChange(event.target.value)}>
          {vehicleOptions.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
        </select>
        <p id="vehicle-preference-hint">Preference only. Capacity, luggage space and availability require confirmation.</p>
        </div><div className="enquiry-field">

        <label htmlFor="pickup">Pickup location</label>
        <input
          id="pickup"
          name="pickup_location"
          placeholder="Town, hotel, or airport"
          required
          minLength={2}
          maxLength={200}
        />

        </div><div className="enquiry-field">
        <label htmlFor="destination">Destination</label>
        <input
          id="destination"
          name="destination"
          required
          minLength={2}
          maxLength={200}
        />

        </div><div className="enquiry-field">
        <label htmlFor="pickup-time">Pickup date and time</label>
        <input
          aria-describedby="pickup-time-hint"
          id="pickup-time"
          name="pickup_datetime"
          type="datetime-local"
          min={`${kenyaDate()}T00:00`}
          onChange={(event) => event.target.setCustomValidity('')}
          required
        />
        <p id="pickup-time-hint">Use Kenya time, EAT.</p>

        </div><div className="enquiry-field">
        <label htmlFor="passengers">Number of passengers</label>
        <input
          id="passengers"
          name="passengers"
          type="number"
          min="1"
          max="1000"
          step="1"
          required
        />

        </div></div>
      </fieldset>
      <fieldset disabled={busy}>
        <legend>2. Your contact details</legend>
        <div className="enquiry-fields"><div className="enquiry-field">
        <label htmlFor="customer-name">Your name</label>
        <input
          id="customer-name"
          name="customer_name"
          minLength={2}
          autoComplete="name"
          required
          maxLength={200}
        />

        </div><div className="enquiry-field">
        <label htmlFor="customer-phone">Phone number</label>
        <input
          id="customer-phone"
          name="phone"
          type="tel"
          minLength={7}
          pattern="[+0-9 ()-]+"
          autoComplete="tel"
          required
          maxLength={30}
        />

        </div><div className="enquiry-field enquiry-field--wide">
        <label htmlFor="customer-email">Email address, optional</label>
        <input
          id="customer-email"
          name="email"
          type="email"
          autoComplete="email"
          maxLength={255}
        />

        </div><div className="enquiry-field enquiry-field--wide">
        <label htmlFor="journey-notes">Journey details, optional</label>
        <textarea
          id="journey-notes"
          name="notes"
          rows={4}
          maxLength={2000}
          placeholder="Luggage, return journey, hire duration, flight number, or accessibility needs"
        />

        </div></div>
        <p>We use your details to respond to this enquiry. Do not include card details or M-Pesa PINs.</p>
        <button className="transport-action" type="submit">Review transport enquiry</button>
      </fieldset>
      </form>
      {review && <div className="customer-review" aria-busy={busy}>
        <h3>Check your journey before sending</h3>
        <p>This is a quote request. Your vehicle is not reserved and no payment is taken.</p>
        <dl>{Object.entries(review).filter(([, value]) => value !== '').map(([key, value]) =>
          <div key={key}><dt>{reviewLabels[key]}</dt><dd>{reviewValue(key, value)}</dd></div>)}</dl>
        <button type="button" disabled={busy} onClick={() => setReview(null)}>Edit journey details</button>
        <button type="button" disabled={busy} onClick={() => submit(review)}>{busy ? 'Sending enquiry…' : 'Send transport enquiry'}</button>
      </div>}
      {error && <p role="alert">{error} <a href="/contact">Contact Kim</a>.</p>}
      </>}
    </section>
  )
}

export default VehicleEnquiry
