import { useState } from 'react'
export default function SiteHeader({transport=false}) {
  const [open,setOpen]=useState(false)
  const home=window.location.pathname==='/'
  return <><a className="skip-link" href="#main-content">Skip to main content</a>
    <header className="site-header"><div className="site-header-inner">
      <a className="site-brand" href="/">Kim’s Safaris</a>
      <button className="site-menu-button" aria-expanded={open} aria-controls="primary-nav" onClick={()=>setOpen(!open)}>{open ? 'Close menu' : 'Menu'}</button>
      <nav id="primary-nav" className={`site-nav${open ? ' is-open' : ''}`} aria-label="Main navigation">
        <a href={home ? '#experiences' : '/experiences'} aria-current={window.location.pathname==='/experiences' ? 'page' : undefined}>Experiences</a>
        <a href="/#destinations">Destinations</a><a href="/transport" aria-current={transport ? 'page' : undefined}>Transfers &amp; Vehicle Hire</a>
        <a href="/our-story" aria-current={window.location.pathname.replace(/\/+$/, '') === '/our-story' ? 'page' : undefined}>Our story</a><a className="nav-plan" href="/#enquiry">Plan my trip</a>
      </nav>
    </div></header></>
}
