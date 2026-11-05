import Home from './Home.jsx'
import AdminLogin from './AdminLogin.jsx'
import './App.css'

function App() {
  const path = window.location.pathname.replace(/\/+$/, '') || '/'

  if (path === '/admin') {
    return <AdminLogin />
  }

  return <Home />
}

export default App