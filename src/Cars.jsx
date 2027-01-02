import { vehicles } from './lib/vehicles.js'
import VehicleImage from './VehicleImage.jsx'

export default function Cars({ selectedVehicle, onSelect, locked }) {
  return <section className="car-hire transfer-vehicles" id="vehicles" aria-labelledby="car-hire-title">
    <div className="transport-section-heading">
      <h2 id="car-hire-title">Choose a vehicle</h2>
      <p className="car-hire__intro">AI-generated vehicle illustrations. Kim confirms the actual vehicle, seating and luggage space with your quote.</p>
    </div>
    <div className="car-hire__grid">
      {vehicles.map(vehicle => <article className="vehicle-card" key={vehicle.id}>
        <VehicleImage vehicle={vehicle} />
        <div className="vehicle-card__body">
          <h3>{vehicle.name}</h3>
          <p>{vehicle.description}</p>
          <p className="vehicle-card__capacity">{vehicle.id === 'bus' ? 'Capacity confirmed on request' : vehicle.capacity}</p>
          <button className="transport-action" type="button" aria-pressed={selectedVehicle === vehicle.id}
            disabled={locked} onClick={() => onSelect(vehicle.id)}>Choose {vehicle.name}</button>
        </div>
      </article>)}
    </div>
  </section>
}
