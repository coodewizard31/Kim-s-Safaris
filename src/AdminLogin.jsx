import { useEffect, useState } from 'react'
import { apiUrl } from './lib/apiUrl.js'
import { supabase } from './lib/supabase.js'
import AdminDashboard from './AdminDashboard.jsx'

function AdminLogin() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [checking, setChecking] = useState(true)
  const [admin, setAdmin] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()

    async function checkExistingSession() {
      try {
        const { data, error: sessionError } =
          await supabase.auth.getSession()

        if (sessionError) {
          throw new Error('Unable to read your session. Sign in again.')
        }

        if (!data.session || controller.signal.aborted) return

        const account = await verifyAdmin(
          data.session.access_token,
          controller.signal,
        )

        if (!controller.signal.aborted) {
          setAdmin(account)
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(err.message)
        }
      } finally {
        if (!controller.signal.aborted) {
          setChecking(false)
        }
      }
    }

    checkExistingSession()

    return () => controller.abort()
  }, [])

  async function verifyAdmin(accessToken, signal) {
    const response = await fetch(apiUrl('/api/admin/me'), {
      headers: {
        Authorization: `Bearer ${accessToken}`,
      },
      signal,
    })

    const data = await response.json().catch(() => null)

    if (!response.ok) {
      throw new Error(
        typeof data?.detail === 'string'
          ? data.detail
          : 'Unable to verify administrator access.',
      )
    }

    if (data?.role !== 'admin' || !data.id) {
      throw new Error('Unexpected administrator response.')
    }

    return data
  }

  async function handleSubmit(event) {
    event.preventDefault()
    if (loading) return

    setLoading(true)
    setError('')
    setAdmin(null)

    try {
      const { data, error: signInError } =
        await supabase.auth.signInWithPassword({
          email: email.trim(),
          password,
        })

      if (signInError || !data.session) {
        throw new Error('Sign-in failed. Check your email and password.')
      }

      setPassword('')

      const account = await verifyAdmin(data.session.access_token)
      setAdmin(account)
    } catch (err) {
      setError(
        err instanceof TypeError
          ? 'Unable to connect. Check the frontend and backend servers.'
          : err.message,
      )
    } finally {
      setLoading(false)
    }
  }

  async function handleSignOut() {
    setLoading(true)
    setError('')

    try {
      const { error: signOutError } = await supabase.auth.signOut()

      if (signOutError) {
        throw new Error('Unable to sign out. Please try again.')
      }

      setAdmin(null)
      setPassword('')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className={`admin-login${admin ? ' admin-authenticated' : ''}`}>
      <section aria-labelledby="admin-login-title">
        <a href="/">Return to website</a>

        <h1 id="admin-login-title">{admin ? 'Administrator dashboard' : 'Administrator sign-in'}</h1>

        {checking ? (
          <p role="status">Checking your session…</p>
        ) : admin ? (
          <>
            <p role="status">Administrator access verified.</p>
            <p>Signed in as {admin.email}</p>

            <button
              type="button"
              onClick={handleSignOut}
              disabled={loading}
            >
              {loading ? 'Signing out…' : 'Sign out'}
            </button>
            <AdminDashboard />
          </>
        ) : (
          <>
            <p>Sign in to your Kim’s Safaris account.</p>

            <form onSubmit={handleSubmit}>
              <label htmlFor="admin-email">Email address</label>
              <input
                id="admin-email"
                name="email"
                type="email"
                autoComplete="username"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                required
                disabled={loading}
              />

              <label htmlFor="admin-password">Password</label>
              <input
                id="admin-password"
                name="password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                required
                disabled={loading}
              />

              <button type="submit" disabled={loading}>
                {loading ? 'Signing in…' : 'Sign in'}
              </button>
            </form>
          </>
        )}

        {error && <p role="alert">{error}</p>}
      </section>
    </main>
  )
}

export default function AdminEntry() {
  if (supabase) return <AdminLogin />
  return <main className="contact-page">
    <h1>Administrator sign-in unavailable</h1>
    <p>Ask the site administrator to check the sign-in configuration.</p>
    <p><a href="/">Return to Kim’s Safaris</a></p>
  </main>
}
