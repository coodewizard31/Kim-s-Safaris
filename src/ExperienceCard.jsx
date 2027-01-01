import { experienceImage } from './lib/experienceImage.js'
import { safariPrice } from './lib/safariPrice.js'
import { editorial } from './lib/experienceEditorial.js'
export default function ExperienceCard({safari,compact=false,featured=false,headingLevel=3}) {
  const Heading = headingLevel === 4 ? 'h4' : 'h3'
  const image=experienceImage(safari)
  const meta=editorial(safari)
  return <article className={`safari-card${compact ? ' compact-card' : ''}`}>
    <img className="coast-card-photo" src={image.src} alt={image.alt} width="1200" height="800" loading="lazy" decoding="async" />
    <div className="coast-card-body">
      <p className="coast-eyebrow">{meta.town}{!featured && !compact ? ` · ${meta.interest}` : ''}</p>
      <Heading><a href={`/experience?id=${encodeURIComponent(safari.id)}`}>{safari.name}</a></Heading>
      {!compact && <p className="coast-card-description">{safari.description}</p>}
    </div>
    <footer className="coast-card-footer"><p className="coast-price">{safariPrice(safari)}</p><a href={`/experience?id=${encodeURIComponent(safari.id)}`}>{compact ? 'Request' : 'View experience'}</a></footer>
  </article>
}
