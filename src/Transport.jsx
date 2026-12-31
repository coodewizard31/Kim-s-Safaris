import { useRef, useState } from 'react'
import SiteHeader from './SiteHeader.jsx'
import SiteFooter from './SiteFooter.jsx'
import VehicleEnquiry from './VehicleEnquiry.jsx'
import { validVehicle } from './lib/vehicles.js'
import './Transport.css'
export default function Transport() {
  const [vehicle,setVehicle]=useState(()=>validVehicle(new URLSearchParams(window.location.search).get('vehicle')))
  const select=useRef(null)
  const [,setLocked]=useState(false)
  return <><SiteHeader transport /><main id="main-content" className="coast-main transfer-page" tabIndex={-1}><div className="coast-container transfer-layout"><div><p className="coast-eyebrow">Quote-only transfer requests</p><h1>From arrival to adventure</h1><p className="transfer-intro">Request an airport or hotel transfer along the coast. Share your route, timing, and luggage details so Kim can confirm arrangements and provide a quote in KES.</p><VehicleEnquiry embedded selectedVehicle={vehicle} onVehicleChange={setVehicle} selectRef={select} onLockedChange={setLocked} /></div><aside className="transfer-sidebar"><img src="/images/coastal/coastal-transfer.jpg" alt="Illustrative coastal transfer vehicle, not a verified vehicle from Kim’s fleet" width="1376" height="768" /><p className="coast-eyebrow">Quote on request</p><h2>How transfers work</h2><p>Transfers are quoted per route and group requirements. Kim reviews your arrival details and replies with a KES quote before any booking is confirmed.</p><p className="transfer-caption">No instant availability or online payment.</p></aside></div></main><SiteFooter /></>
}
