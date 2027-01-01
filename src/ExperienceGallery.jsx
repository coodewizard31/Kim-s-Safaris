import ExperienceCard from './ExperienceCard.jsx'
import { editorial } from './lib/experienceEditorial.js'

import { experienceGroups } from './lib/experienceGroups.js'

export default function ExperienceGallery({ safaris, grouped = true, headingLevel = 2, idPrefix = 'catalogue' }) {
  if (!grouped) return <div className="safari-grid">{safaris.map(safari => <ExperienceCard key={safari.id} safari={safari} />)}</div>
  const Heading = headingLevel === 3 ? 'h3' : 'h2'
  return <div className="experience-groups">{experienceGroups.map(group => {
    const experiences = safaris.filter(safari => editorial(safari).interest.toLowerCase() === group.id)
    if (!experiences.length) return null
    const id = `${idPrefix}-${group.id}`
    return <section className="experience-group" key={group.id} aria-labelledby={id}>
      <div className="experience-group-heading"><div><Heading id={id}>{group.title} <span>({experiences.length})</span></Heading><p>{group.description}</p></div></div>
      <div className="safari-grid">{experiences.map(safari => <ExperienceCard key={safari.id} safari={safari} headingLevel={headingLevel + 1} />)}</div>
    </section>
  })}</div>
}
