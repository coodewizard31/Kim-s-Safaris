import Home from './Home.jsx'
import AdminLogin from './AdminLogin.jsx'
import './App.css'
import ThemeToggle from './ThemeToggle.jsx'

function App() {
  const path = window.location.pathname.replace(/\/+$/, '') || '/'

  return (
    <>
      <ThemeToggle />
      {path === '/admin' ? <AdminLogin /> : <Home />}
    </>
  )
}

export default App
