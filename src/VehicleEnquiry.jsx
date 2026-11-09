import { useEffect, useRef, useState } from 'react'
import { enquiryPayload, kenyaDate } from './lib/customerRequest.js'
import useCustomerSubmit from './lib/useCustomerSubmit.js'

const reviewLabels = { vehicle: 'Preferred vehicle', pickup_location: 'Pickup location', destination: 'Destination', pickup_datetime: 'Pickup date and time (EAT)', passengers: 'Passengers', customer_name: 'Name', phone: 'Phone', email: 'Email', notes: 'Journey details' }
const vehicleLabels = { 'toyota-aqua': 'Toyota Aqua', 'toyota-wish': 'Toyota Wish', 'toyota-noah': 'Toyota Noah', bus: 'Bus', 'help-me-choose': 'Help me choose' }
function reviewValue(key, value) {
  if (key === 'vehicle') return vehicleLabels[value]
  if (key === 'pickup_datetime') return new Intl.DateTimeFormat('en-KE', { timeZone: 'Africa/Nairobi', dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))
  return String(value)
}

function VehicleEnquiry() {
  const { busy, error, result, submit } = useCustomerSubmit('vehicle-enquiries', 'enquiry_id')
  const [review, setReview] = useState(null)
  const heading = useRef(null)
  useEffect(() => { if (review || result) heading.current?.focus() }, [review, result])
  return (
    <section
      className="vehicle-enquiry"
      id="vehicle-enquiry"
      aria-labelledby="vehicle-enquiry-title"
    >
      <h2 id="vehicle-enquiry-title" ref={heading} tabIndex={-1}>Request a transport quote</h2>

      <p>
        Share your journey details. Price and availability require
        confirmation before booking.
      </p>

      {result ? <div role="status">
        <p>Enquiry #{result.enquiry_id} received. Status: awaiting confirmation.</p>
        <p>{review.pickup_location} to {review.destination}, {reviewValue('pickup_datetime', review.pickup_datetime)} EAT. {review.passengers} passengers.</p>
        <p>Kim will contact you to confirm vehicle availability, your journey details, the quote and payment arrangements. Your vehicle is not yet reserved. No payment has been taken.</p>
        <p>Keep this reference for follow-up. This page does not send a confirmation email.</p>
      </div> : <>
      <form hidden={Boolean(review)} aria-busy={busy} onSubmit={(event) => {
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
        <legend>Your journey and contact details</legend>
        <label htmlFor="vehicle">Preferred vehicle</label>
        <select id="vehicle" name="vehicle" required defaultValue="">
          <option value="" disabled>Select a vehicle</option>
          <option value="toyota-aqua">Toyota Aqua</option>
          <option value="toyota-wish">Toyota Wish</option>
          <option value="toyota-noah">Toyota Noah</option>
          <option value="bus">Bus</option>
          <option value="help-me-choose">Help me choose</option>
        </select>

        <label htmlFor="pickup">Pickup location</label>
        <input
          id="pickup"
          name="pickup_location"
          placeholder="Town, hotel, or airport"
          required
          maxLength={200}
        />

        <label htmlFor="destination">Destination</label>
        <input
          id="destination"
          name="destination"
          required
          maxLength={200}
        />

        <label htmlFor="pickup-time">Pickup date and time</label>
        <input
          id="pickup-time"
          name="pickup_datetime"
          type="datetime-local"
          min={`${kenyaDate()}T00:00`}
          onChange={(event) => event.target.setCustomValidity('')}
          required
        />
        <p>Use Kenya time, EAT.</p>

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

        <label htmlFor="customer-name">Your name</label>
        <input
          id="customer-name"
          name="customer_name"
          minLength={2}
          autoComplete="name"
          required
          maxLength={200}
        />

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

        <label htmlFor="customer-email">Email address, optional</label>
        <input
          id="customer-email"
          name="email"
          type="email"
          autoComplete="email"
          maxLength={255}
        />

        <label htmlFor="journey-notes">Journey details, optional</label>
        <textarea
          id="journey-notes"
          name="notes"
          rows={4}
          maxLength={2000}
          placeholder="Luggage, return journey, hire duration, flight number, or accessibility needs"
        />

        <p>We use your details to respond to this enquiry. Do not include card details or M-Pesa PINs.</p>
        <button type="submit">Review transport enquiry</button>
      </fieldset>
      </form>
      {review && <div className="customer-review" aria-busy={busy}>
        <h3>Check before sending</h3>
        <dl>{Object.entries(review).filter(([, value]) => value !== '').map(([key, value]) =>
          <div key={key}><dt>{reviewLabels[key]}</dt><dd>{reviewValue(key, value)}</dd></div>)}</dl>
        <button type="button" disabled={busy} onClick={() => setReview(null)}>Edit journey details</button>
        <button type="button" disabled={busy} onClick={() => submit(review)}>{busy ? 'Sending enquiry…' : 'Send transport enquiry'}</button>
      </div>}
      {error && <p role="alert">{error}</p>}
      </>}
    </section>
  )
}

export default VehicleEnquiry