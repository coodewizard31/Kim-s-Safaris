import { vehicles } from './lib/vehicles.js'
import VehicleImage from './VehicleImage.jsx'

export default function Cars({ selectedVehicle, onSelect }) {
  return <section className="car-hire" id="vehicles" aria-labelledby="car-hire-title">
    <div className="transport-section-heading">
      <p className="car-hire__eyebrow">TRANSPORT &amp; CAR HIRE</p>
      <h2 id="car-hire-title">Find the right vehicle for your journey.</h2>
      <p className="car-hire__intro">Explore our vehicle options and choose what suits your trip. Not sure which one to pick? Tell us where you're going, and we'll help you decide.</p>
    </div>
    <div className="car-hire__grid">
      {vehicles.map((vehicle) => <article className="vehicle-card" key={vehicle.id}>
        <VehicleImage vehicle={vehicle} />
        <div className="vehicle-card__body">
          <h3>{vehicle.name}</h3><p>{vehicle.description}</p>
          <dl><dt>Seating capacity</dt><dd>{vehicle.capacity ?? 'To be confirmed'}</dd></dl>
          <p className="vehicle-card__price">Quote on request</p>
          <button className="transport-action" type="button" aria-pressed={selectedVehicle === vehicle.id} onClick={() => onSelect(vehicle.id)}>Choose {vehicle.name}</button>
        </div>
      </article>)}
    </div>
    <p className="car-hire__notice">Vehicle availability, capacity, luggage space and rates are confirmed when you request a quote.</p>
    <div className="transport-recommendation"><div><h3>Not sure which vehicle fits?</h3><p>Tell us your passenger count, luggage needs and route. We’ll help you choose.</p></div><button className="transport-action transport-action--secondary" type="button" onClick={() => onSelect('help-me-choose')}>Help me choose</button></div>
  </section>
}
