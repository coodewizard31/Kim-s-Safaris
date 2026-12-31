import { useEffect, useRef, useState } from 'react'
import { kenyaDate } from './lib/customerRequest.js'
import useCustomerSubmit from './lib/useCustomerSubmit.js'
import { safariPrice } from './lib/safariPrice.js'

export default function BookingRequest({ safari, onClose, experiences, onExperienceChange, focusOnMount = true, catalogueLoading = false, catalogueError = '', onRetry }) {
  const heading = useRef(null)
  const [review, setReview] = useState(null)
  const { busy, error, result, submit } = useCustomerSubmit('bookings', 'booking_id')
  useEffect(() => { if (focusOnMount || result || review) heading.current?.focus() }, [result, review, focusOnMount])
  return <section className="customer-form" aria-labelledby="booking-request-title" aria-busy={busy}>
    <h3 id="booking-request-title" ref={heading} tabIndex={-1}>{result ? 'Request received' : safari ? `Request ${safari.name}` : 'Your trip details'}</h3>
    {result ? <div role="status">
      <p>Reference: Booking #{result.booking_id}. Status: awaiting confirmation.</p>
      <p>{safari.name}, {result.travel_date}, {result.number_of_guests} guests.</p>
      <p>Kim will confirm availability, departure details, the final quote and payment arrangements using your contact details. Your booking is not yet confirmed. No payment has been taken.</p>
      <p>Keep this reference when you <a href="/contact">contact Kim</a>.</p>
      <p>This page does not send a confirmation email.</p>
    </div> : <>
      {safari && <><p>Departure: {safari.departure_location || 'To be confirmed'}. Duration: {safari.duration || 'To be confirmed'}.</p>
      <p>Listed price: {safariPrice(safari)}.</p></>}
      <p>Kim will confirm availability and the final quote. Sending this request does not reserve your trip or take payment.</p>
      <p>If you sent a request and lost the confirmation, <a href="/contact">contact Kim</a> before sending another.</p>
      {experiences && !safari && <p>Choose a published experience before sending your request. Your contact and travel fields stay available while experiences load.</p>}
      {catalogueLoading && <p role="status">Loading experience options…</p>}
      {catalogueError && <div role="alert"><p>{catalogueError}</p><button type="button" onClick={onRetry}>Retry experience options</button><a href="/contact">Contact Kim</a></div>}
      <form onSubmit={(event) => {
        event.preventDefault()
        if (!safari) return
        const values = Object.fromEntries(new FormData(event.currentTarget))
        setReview({ ...values, safari_package_id: safari.id, number_of_guests: Number(values.number_of_guests) })
      }} hidden={Boolean(review)}>
        <fieldset disabled={busy}>
          <legend>Your travel and contact details</legend>
          {experiences && <label>Experience<select aria-label="Experience" required disabled={catalogueLoading || experiences.length === 0} value={safari?.id || ''} onChange={e=>onExperienceChange(experiences.find(s=>String(s.id)===e.target.value))}><option value="" disabled>{catalogueLoading ? 'Loading experiences…' : experiences.length ? 'Choose an experience' : 'Experiences unavailable'}</option>{experiences.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label>}
          <label>Name<input name="customer_name" minLength={2} maxLength={200} autoComplete="name" required /></label>
          <label>Email<input name="email" type="email" maxLength={255} autoComplete="email" required /></label>
          <label>Phone, including country code for international numbers<input name="phone" type="tel" minLength={7} maxLength={30} pattern="[+0-9 ()-]+" autoComplete="tel" required /></label>
          <label>Travel date, Kenya time<input name="travel_date" type="date" min={kenyaDate()} required /></label>
          <label>Number of guests<input name="number_of_guests" type="number" min="2" max="1000" step="1" defaultValue="2" required /></label>
          <p>We use these details to respond to your booking request. Do not include card details or M-Pesa PINs.</p>
          <button type="submit" disabled={!safari || catalogueLoading}>Review booking request</button>
        </fieldset>
      </form>
      {review && <div>
        <h4>Check before sending</h4>
        <dl><dt>Experience</dt><dd>{safari.name}</dd><dt>Travel date</dt><dd>{review.travel_date}</dd>
          <dt>Guests</dt><dd>{review.number_of_guests}</dd><dt>Name</dt><dd>{review.customer_name}</dd>
          <dt>Email</dt><dd>{review.email}</dd><dt>Phone</dt><dd>{review.phone}</dd></dl>
        <button type="button" disabled={busy} onClick={() => setReview(null)}>Edit details</button>
        <button type="button" disabled={busy} onClick={() => submit(review)}>{busy ? 'Sending request…' : 'Send booking request'}</button>
      </div>}
      {error && <p role="alert">{error} <a href="/contact">Contact Kim</a>.</p>}
    </>}
    <button type="button" disabled={busy} onClick={onClose}>{result ? 'Done' : experiences ? 'Clear form' : 'Close request'}</button>
  </section>
}
