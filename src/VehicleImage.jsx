import { useState } from 'react'

export default function VehicleImage({ vehicle }) {
  const [failed, setFailed] = useState(false)
  if (vehicle.image && !failed) return <img className="vehicle-photo" src={vehicle.image} alt={vehicle.id === 'bus' ? 'Luxury safari coach' : `${vehicle.id === 'toyota-noah' ? 'Glossy black' : 'Pearl white'} ${vehicle.name}`} decoding="async" loading="lazy" width="600" height="400" onError={() => setFailed(true)} />
  return <div className="vehicle-photo vehicle-photo--placeholder">
    <svg viewBox="0 0 240 120" aria-hidden="true" focusable="false">
      <path d="M24 85h192M44 80V57l16-9 18-25h76l23 25 20 9v23M60 48h115M93 25l-8 23m49-23 9 23M48 64h20m104 0h20" />
      <circle cx="75" cy="81" r="12" /><circle cx="165" cy="81" r="12" />
    </svg>
    <span>Vehicle photograph to be added</span>
    <span className="vehicle-photo__note">Illustration, not a fleet photograph</span>
  </div>
}
