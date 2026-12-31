const images = [
  [/malindi.*heritage|heritage.*malindi/i, 'vasco-da-gama', 'Vasco da Gama Pillar, a stop on the heritage route'],
  [/arabuko[ -]?sokoke/i, 'gedi-ruins', 'Forest scene reused from the approved Stitch set, not verified Arabuko-Sokoke photography'],
  [/gedi|gede/i, 'gedi-ruins', 'Forest and coral-stone ruins'],
  [/mida/i, 'mida-creek', 'Mangrove boardwalk beside a tidal creek'],
  [/safari\s*blue|blue\s*safari/i, 'safari-blue', 'Turquoise coastal water and a boat'],
  [/vasco/i, 'vasco-da-gama', 'A pillar on a rocky coastal headland'],
  [/falconry/i, 'falconry-malindi', 'A bird in a leafy sanctuary setting'],
  [/snake/i, 'watamu-snake-farm', 'A leafy garden and conservation setting'],
  [/marafa|hell.?s kitchen/i, 'marafa', 'Warm sandstone canyon formations'],
]
export const coastalHero = { src: '/images/coastal/coastal-sailboat.jpg', alt: 'Illustrative coastal image: a sailboat on turquoise water' }
export function experienceImage(safari) {
  const match = images.find(([pattern]) => pattern.test(safari.name || ''))
  if (!match) return safari.category === 'wildlife_safari'
    ? { src: '/images/safari-hero.webp', alt: 'Safari landscape' }
    : coastalHero
  return { src: `/images/coastal/${match[1]}.jpg`, alt: `Illustrative experience image: ${match[2]}` }
}
