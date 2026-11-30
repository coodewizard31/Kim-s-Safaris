// Vehicle seating supplied by the user on 10 November 2026. Driver and luggage arrangements need confirmation.
export const vehicles = [
  { id: 'toyota-aqua', name: 'Toyota Aqua', description: 'An option for local journeys and transfer enquiries.', capacity: '5 seats', image: '/images/Pearl white Toyota Aqua.webp' },
  { id: 'toyota-wish', name: 'Toyota Wish', description: 'An option for family travel and coastal journeys.', capacity: '7 seats', image: '/images/Pearl White Toyota Wish.webp' },
  { id: 'toyota-noah', name: 'Toyota Noah', description: 'An option for group travel and transfer enquiries.', capacity: '7 seats', image: '/images/Glossy Black Toyota Noah.webp' },
  { id: 'bus', name: 'Bus / Coach', description: 'An option for larger groups. Vehicle size requires confirmation.', capacity: 'Based on the number of customers', image: '/images/Luxury Safari Coach.webp' },
]
export const vehicleOptions = [...vehicles, { id: 'help-me-choose', name: 'Help me choose' }]
export function validVehicle(value) {
  return vehicleOptions.some((vehicle) => vehicle.id === value) ? value : 'help-me-choose'
}
