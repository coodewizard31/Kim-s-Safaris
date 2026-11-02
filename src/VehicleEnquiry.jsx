function VehicleEnquiry() {
  return (
    <section
      className="vehicle-enquiry"
      id="vehicle-enquiry"
      aria-labelledby="vehicle-enquiry-title"
    >
      <h2 id="vehicle-enquiry-title">Request a transport quote</h2>

      <p>
        Share your journey details. Price and availability require
        confirmation before booking.
      </p>

      <form onSubmit={(event) => event.preventDefault()}>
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
          required
        />
        <p>Use Kenya time, EAT.</p>

        <label htmlFor="passengers">Number of passengers</label>
        <input
          id="passengers"
          name="passengers"
          type="number"
          min="1"
          step="1"
          required
        />

        <label htmlFor="customer-name">Your name</label>
        <input
          id="customer-name"
          name="customer_name"
          autoComplete="name"
          required
          maxLength={200}
        />

        <label htmlFor="customer-phone">Phone number</label>
        <input
          id="customer-phone"
          name="phone"
          type="tel"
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

        <button type="submit" disabled>
          Enquiry submission coming next
        </button>
      </form>
    </section>
  )
}

export default VehicleEnquiry