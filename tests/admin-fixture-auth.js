export const authModule = `
const session = () => {
  const id = localStorage.getItem('fixture-admin')
  return id ? { access_token: id } : null
}
export const supabase = { auth: {
  getSession: async () => ({ data: { session: session() }, error: null }),
  signInWithPassword: async ({ email, password }) => {
    const id = email.split('@')[0]
    if (!['first-admin', 'second-admin', 'outsider'].includes(id) || password !== 'fixture-password') {
      return { data: { session: null }, error: { message: 'invalid' } }
    }
    localStorage.setItem('fixture-admin', id)
    return { data: { session: session() }, error: null }
  },
  signOut: async () => { localStorage.removeItem('fixture-admin'); return { error: null } },
} }
`
