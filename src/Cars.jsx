const vehicles = [
  {
    id: 'toyota-aqua',
    name: 'Toyota Aqua',
    description: 'An option for local journeys and transfer enquiries.',
  },
  {
    id: 'toyota-wish',
    name: 'Toyota Wish',
    description: 'An option for family travel and coastal journeys.',
  },
  {
    id: 'toyota-noah',
    name: 'Toyota Noah',
    description: 'An option for group travel and transfer enquiries.',
  },
  {
    id: 'bus',
    name: 'Bus',
    description: 'An option for larger groups. Vehicle size requires confirmation.',
  },
]

function Cars() {
  return (
    <section
      className="car-hire"
      id="car-hire"
      aria-labelledby="car-hire-title"
    >
      <p className="car-hire__eyebrow">Travel along the coast</p>
      <h2 id="car-hire-title">Taxi & Car Hire</h2>

      <p className="car-hire__intro">
        Explore vehicle options for journeys around Malindi and Watamu.
        Request a quote for your route and travel dates.
      </p>

      <p className="car-hire__notice">
        Development preview. Vehicle availability, driver arrangements,
        passenger capacity, luggage space, and rates require confirmation.
      </p>

      <div className="car-hire__grid">
        {vehicles.map((vehicle) => (
          <article className="vehicle-card" key={vehicle.id}>
            <h3>{vehicle.name}</h3>
            <p>{vehicle.description}</p>
            <p className="vehicle-card__price">Price on request</p>
          </article>
        ))}
      </div>
    </section>
  )
}

export default Cars