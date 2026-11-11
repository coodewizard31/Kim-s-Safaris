import './App.css'
import Contact from './Contact.jsx'
import Home from './Home.jsx'
import Transport from './Transport.jsx'
import AdminLogin from './AdminLogin.jsx'
import ThemeToggle from './ThemeToggle.jsx'

function App() {
  const path = window.location.pathname.replace(/\/+$/, '') || '/'

  return (
    <>
      <ThemeToggle />
      {path === '/admin' ? <AdminLogin /> : path === '/transport' ? <Transport /> : path === '/contact' ? <Contact /> : <Home />}
    </>
  )
}

export default App
