import { lazy, Suspense, useEffect } from 'react'
import './App.css'
import Contact from './Contact.jsx'
import Home from './Home.jsx'
import SiteHeader from './SiteHeader.jsx'
import ThemeToggle from './ThemeToggle.jsx'
import Transport from './Transport.jsx'

const AdminLogin = lazy(() => import('./AdminLogin.jsx'))
const pageTitles = {
  '/': 'Kim’s Safaris | Safari Experiences & Transport Enquiries',
  '/transport': 'Transport & Car Hire | Kim’s Safaris',
  '/contact': 'Contact Us | Kim’s Safaris',
  '/admin': 'Administrator Sign-in | Kim’s Safaris',
}

function App() {
  const path = window.location.pathname.replace(/\/+$/, '') || '/'
  const title = pageTitles[path] ?? 'Page Unavailable | Kim’s Safaris'

  useEffect(() => {
    document.title = title
    if (Object.hasOwn(pageTitles, path) && path !== '/admin') return
    if (document.head.querySelector('meta[name="robots"]')) return
    const robots = document.createElement('meta')
    robots.name = 'robots'
    robots.content = 'noindex'
    document.head.append(robots)
    return () => robots.remove()
  }, [path, title])

  let page
  switch (path) {
    case '/': page = <Home />; break
    case '/transport': page = <Transport />; break
    case '/contact': page = <Contact />; break
    case '/admin':
      page = <Suspense fallback={<main><p role="status">Loading administrator sign-in…</p></main>}><AdminLogin /></Suspense>
      break
    default:
      page = <><SiteHeader /><main id="main-content" className="contact-page" tabIndex={-1}>
        <h1>Page unavailable</h1>
        <p><a href="/">Return to Kim’s Safaris</a></p>
      </main></>
  }

  return <><ThemeToggle />{page}</>
}

export default App
