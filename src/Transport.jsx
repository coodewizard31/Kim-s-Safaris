import { useRef, useState } from 'react'
import Cars from './Cars.jsx'
import SiteHeader from './SiteHeader.jsx'
import SiteFooter from './SiteFooter.jsx'
import VehicleEnquiry from './VehicleEnquiry.jsx'
import { validVehicle } from './lib/vehicles.js'
import './Transport.css'

export default function Transport() {
  const [vehicle, setVehicle] = useState(() => validVehicle(new URLSearchParams(window.location.search).get('vehicle')))
  const [locked, setLocked] = useState(false)
  const select = useRef(null)

  function chooseVehicle(id) {
    if (locked) return
    setVehicle(id)
    select.current?.focus()
  }

  return <>
    <SiteHeader transport />
    <main id="main-content" className="coast-main transfer-page" tabIndex={-1}>
      <div className="coast-container">
        <header className="transfer-heading">
          <h1>Transfers &amp; Vehicle Hire</h1>
          <p className="transfer-intro">Arrange an airport or hotel transfer, or enquire about vehicle hire along the Kenya coast. Share your route, travel dates and group size for a quote in KES.</p>
          <a className="transport-action transport-action--secondary" href="#vehicle-enquiry">Request a quote</a>
        </header>
        <Cars selectedVehicle={vehicle} onSelect={chooseVehicle} locked={locked} />
        <div className="transfer-layout">
          <VehicleEnquiry embedded selectedVehicle={vehicle} onVehicleChange={setVehicle} selectRef={select} onLockedChange={setLocked} />
          <aside className="transfer-sidebar">
            <h2>How quotes work</h2>
            <p>Kim reviews your journey, passenger count and luggage needs, then confirms vehicle availability and sends a quote before you book.</p>
          </aside>
        </div>
      </div>
    </main>
    <SiteFooter />
  </>
}
