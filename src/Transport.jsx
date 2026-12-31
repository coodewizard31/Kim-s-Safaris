import { useRef, useState } from 'react'
import SiteHeader from './SiteHeader.jsx'
import SiteFooter from './SiteFooter.jsx'
import VehicleEnquiry from './VehicleEnquiry.jsx'
import { validVehicle } from './lib/vehicles.js'
import './CustomerForms.css'
import './Transport.css'

export default function Transport() {
  const [vehicle, setVehicle] = useState(() => validVehicle(new URLSearchParams(window.location.search).get('vehicle')))
  const select = useRef(null)
  const [locked, setLocked] = useState(false)
  function choose(value) {
    if (locked) return
    setVehicle(value)
    select.current?.focus()
    select.current?.scrollIntoView({ block: 'center', behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
  }
  return <>
    <SiteHeader transport />
    <main id="main-content" tabIndex={-1}>
      <section className="transport-hero" aria-labelledby="transport-title">
        <div><p className="car-hire__eyebrow">Your journey, your plans</p><h1 id="transport-title">From arrival<br />to adventure.</h1><p>Request a transfer from any coastal town. Share your route, timing and group details so Kim can confirm arrangements and provide a quote.</p><div className="transport-actions"><a className="transport-action" href="#vehicle-enquiry">Request a transfer quote</a><button className="transport-text-action" type="button" disabled={locked} onClick={() => choose('help-me-choose')}>Ask for a recommendation</button></div></div>
        <aside className="transport-process" aria-label="How transport enquiries work"><p className="car-hire__eyebrow">Plan with confidence</p><ol><li><strong>Choose or ask</strong><span>Select a preference or get help choosing.</span></li><li><strong>Share your journey</strong><span>Add your route, date and passenger count.</span></li><li><strong>Review your quote</strong><span>Kim confirms availability and pricing before booking.</span></li></ol><p>No payment is taken with your enquiry.</p></aside>
      </section>
      <VehicleEnquiry selectedVehicle={vehicle} onVehicleChange={setVehicle} selectRef={select} onLockedChange={setLocked} />
      <footer className="transport-footer"><a href="/#safaris">Explore safari experiences</a><a href="/">Back to home</a></footer>
    </main><SiteFooter />
  </>
}
