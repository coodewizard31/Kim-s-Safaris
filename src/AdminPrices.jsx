import { useEffect, useState } from 'react'
import { supabase } from './lib/supabase.js'

const detailFields = [
  {
    name: 'name',
    label: 'Experience name',
    minLength: 2,
    maxLength: 200,
  },
  {
    name: 'description',
    label: 'Description',
    minLength: 10,
    maxLength: 1000,
    multiline: true,
  },
  {
    name: 'category',
    label: 'Category',
    options: [
      ['wildlife_safari', 'Wildlife safari'],
      ['coastal_experience', 'Coastal experience'],
    ],
  },
  {
    name: 'departure_location',
    label: 'Departure location',
    minLength: 2,
    maxLength: 200,
  },
  {
    name: 'duration',
    label: 'Duration',
    minLength: 2,
    maxLength: 100,
  },
  {
    name: 'pricing_basis',
    label: 'Pricing basis',
    options: [
      ['per_person', 'Per person'],
      ['per_group', 'Per group'],
      ['per_person_sharing', 'Per person sharing a room'],
    ],
  },
]

function getDetails(safari) {
  return Object.fromEntries(
    detailFields.map((field) => [
      field.name,
      safari[field.name] ?? '',
    ]),
  )
}

function validPackage(safari, expectedId) {
  return (
    safari &&
    safari.id === expectedId &&
    typeof safari.is_published === 'boolean'
  )
}

async function adminRequest(path, options = {}) {
  const { data, error } = await supabase.auth.getSession()

  if (error || !data.session) {
    throw new Error('Your session has expired. Sign out and sign in again.')
  }

  const response = await fetch(path, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
      Authorization: `Bearer ${data.session.access_token}`,
    },
  })

  const result = await response.json().catch(() => null)

  if (!response.ok) {
    if (typeof result?.detail === 'string') {
      throw new Error(result.detail)
    }

    if (Array.isArray(result?.detail)) {
      const messages = result.detail.map((issue) => {
        const field = issue.loc?.slice(1).join('.') || 'Entry'
        return `${field}: ${issue.msg}`
      })

      throw new Error(messages.join(' '))
    }

    throw new Error('Unable to complete the request.')
  }

  return result
}

function AdminPrices() {
  const [safaris, setSafaris] = useState([])
  const [draftName, setDraftName] = useState('')
  const [prices, setPrices] = useState({})
  const [details, setDetails] = useState({})
  const [loading, setLoading] = useState(true)
  const [pendingAction, setPendingAction] = useState(null)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  useEffect(() => {
    const controller = new AbortController()

    async function loadExperiences() {
      try {
        const result = await adminRequest('/api/admin/safaris', {
          signal: controller.signal,
        })

        if (
          !Array.isArray(result?.safaris) ||
          result.safaris.some(
            (safari) => typeof safari.is_published !== 'boolean',
          )
        ) {
          throw new Error('Unexpected experience response.')
        }

        if (controller.signal.aborted) return

        setSafaris(result.safaris)

        setPrices(
          Object.fromEntries(
            result.safaris.map((safari) => [safari.id, safari.price]),
          ),
        )

        setDetails(
          Object.fromEntries(
            result.safaris.map((safari) => [
              safari.id,
              getDetails(safari),
            ]),
          ),
        )
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(
            err instanceof TypeError
              ? 'Unable to connect. Check the backend server.'
              : err.message,
          )
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      }
    }

    loadExperiences()

    return () => controller.abort()
  }, [])

  async function createDraft(event) {
    event.preventDefault()
    if (pendingAction !== null) return
    const name = draftName.trim()
    if (name.length < 2 || name.length > 200) {
      setError('Enter an experience name between 2 and 200 characters.')
      setMessage('')
      return
    }
    setPendingAction({ type: 'create' })
    setError('')
    setMessage('')
    try {
      const result = await adminRequest('/api/admin/safaris', {
        method: 'POST',
        body: JSON.stringify({ name }),
      })
      const created = result?.safari
      if (!Number.isInteger(created?.id) || !validPackage(created, created.id) || created.is_published) {
        throw new Error('Unexpected creation response. Refresh to check the saved record before trying again.')
      }
      setSafaris((current) => [...current, created])
      setPrices((current) => ({ ...current, [created.id]: created.price ?? '' }))
      setDetails((current) => ({ ...current, [created.id]: getDetails(created) }))
      setDraftName('')
      setMessage(`Hidden draft created for ${created.name}. Complete its details and price before publishing.`)
    } catch (err) {
      setError(err instanceof TypeError
        ? 'Connection interrupted. Refresh to check whether the draft was saved before trying again.'
        : err.message)
    } finally {
      setPendingAction(null)
    }
  }

  async function updatePackage(safari, action, payload) {
    if (pendingAction !== null) return

    setPendingAction({ id: safari.id, type: action })
    setError('')
    setMessage('')

    try {
      const result = await adminRequest(
        `/api/admin/safaris/${safari.id}/${action}`,
        {
          method: 'PATCH',
          body: JSON.stringify(payload),
        },
      )

      if (!validPackage(result?.safari, safari.id)) {
        throw new Error(
          'Unexpected update response. Refresh to check the saved record.',
        )
      }

      const updated = result.safari

      setSafaris((current) =>
        current.map((item) =>
          item.id === updated.id ? updated : item,
        ),
      )

      if (action === 'price') {
        setPrices((current) => ({
          ...current,
          [updated.id]: updated.price,
        }))
      }

      if (action === 'details') {
        setDetails((current) => ({
          ...current,
          [updated.id]: getDetails(updated),
        }))
      }

      setMessage(
        action === 'visibility'
          ? `${updated.name} is now ${
              updated.is_published ? 'published' : 'hidden'
            }.`
          : `${action === 'price' ? 'Price' : 'Details'} saved for ${
              updated.name
            }.`,
      )
    } catch (err) {
      setError(
        err instanceof TypeError
          ? 'Unable to connect. Check the backend server.'
          : err.message,
      )
    } finally {
      setPendingAction(null)
    }
  }

  function savePrice(event, safari) {
    event.preventDefault()

    const price = String(prices[safari.id] ?? '').trim()

    if (
      !/^\d+(\.\d{1,2})?$/.test(price) ||
      Number(price) <= 0 ||
      Number(price) > 9999999999.99
    ) {
      setError(
        'Enter a positive price up to 9,999,999,999.99 with no more than two decimal places.',
      )
      setMessage('')
      return
    }

    updatePackage(safari, 'price', { price })
  }

  function saveDetails(event, safari) {
    event.preventDefault()

    const payload = Object.fromEntries(
      Object.entries(details[safari.id]).map(([key, value]) => [
        key,
        value.trim(),
      ]),
    )

    for (const field of detailFields) {
      const value = payload[field.name]

      if (
        !value ||
        (field.minLength && value.length < field.minLength) ||
        (field.maxLength && value.length > field.maxLength) ||
        (field.options &&
          !field.options.some(([option]) => option === value))
      ) {
        setError(`Check the ${field.label.toLowerCase()} field.`)
        setMessage('')
        return
      }
    }

    updatePackage(safari, 'details', payload)
  }

  function changeDetail(safariId, field, value) {
    setDetails((current) => ({
      ...current,
      [safariId]: {
        ...current[safariId],
        [field]: value,
      },
    }))

    setMessage('')
  }

  const busy = pendingAction !== null

  return (
    <div className="admin-prices">
      <h2>Experience management</h2>
      <p>
        Saved changes apply immediately. Hide an experience while preparing
        its details.
      </p>

      <form className="admin-experience" onSubmit={createDraft}>
        <h3>Add experience</h3>
        <p>Start with a name. New drafts stay hidden until you complete the details, save a price and publish.</p>
        <div className="admin-field">
          <label htmlFor="draft-name">Experience name</label>
          <input id="draft-name" type="text" value={draftName}
            onChange={(event) => setDraftName(event.target.value)}
            required minLength={2} maxLength={200} disabled={busy || loading} />
        </div>
        <button type="submit" disabled={busy || loading}>
          {pendingAction?.type === 'create' ? 'Creating draft…' : 'Create hidden draft'}
        </button>
      </form>

      {loading && <p role="status">Loading experiences…</p>}
      {error && <p role="alert">{error}</p>}
      {message && <p role="status">{message}</p>}

      {!loading && !error && safaris.length === 0 && (
        <p>No experiences have been added.</p>
      )}

      {safaris.map((safari) => (
        <article className="admin-experience" key={safari.id}>
          <h3>{safari.name}</h3>

          <p>
            Visibility: {safari.is_published ? 'Published' : 'Hidden'}
          </p>

          <details className="admin-details-editor">
            <summary>Edit experience details</summary>

            <form onSubmit={(event) => saveDetails(event, safari)}>
              {detailFields.map((field) => {
                const id = `${field.name}-${safari.id}`

                return (
                  <div className="admin-field" key={field.name}>
                    <label htmlFor={id}>{field.label}</label>

                    {field.options ? (
                      <select
                        id={id}
                        value={details[safari.id]?.[field.name] ?? ''}
                        onChange={(event) =>
                          changeDetail(
                            safari.id,
                            field.name,
                            event.target.value,
                          )
                        }
                        required
                        disabled={busy}
                      >
                        <option value="" disabled>
                          Select an option
                        </option>

                        {field.options.map(([value, label]) => (
                          <option key={value} value={value}>
                            {label}
                          </option>
                        ))}
                      </select>
                    ) : field.multiline ? (
                      <textarea
                        id={id}
                        rows={5}
                        value={details[safari.id]?.[field.name] ?? ''}
                        onChange={(event) =>
                          changeDetail(
                            safari.id,
                            field.name,
                            event.target.value,
                          )
                        }
                        minLength={field.minLength}
                        maxLength={field.maxLength}
                        required
                        disabled={busy}
                      />
                    ) : (
                      <input
                        id={id}
                        type="text"
                        value={details[safari.id]?.[field.name] ?? ''}
                        onChange={(event) =>
                          changeDetail(
                            safari.id,
                            field.name,
                            event.target.value,
                          )
                        }
                        minLength={field.minLength}
                        maxLength={field.maxLength}
                        required
                        disabled={busy}
                      />
                    )}
                  </div>
                )
              })}

              <button type="submit" disabled={busy}>
                {pendingAction?.id === safari.id &&
                pendingAction.type === 'details'
                  ? 'Saving details…'
                  : 'Save details'}
              </button>
            </form>
          </details>

          <form
            className="admin-price-form"
            onSubmit={(event) => savePrice(event, safari)}
          >
            <p>
              Current price: {safari.price == null ? 'Not set' : `${safari.currency} ${safari.price}`}
            </p>

            <label htmlFor={`price-${safari.id}`}>
              New price in {safari.currency}
            </label>

            <input
              id={`price-${safari.id}`}
              type="number"
              min="0.01"
              max="9999999999.99"
              step="0.01"
              value={prices[safari.id] ?? ''}
              onChange={(event) => {
                setPrices((current) => ({
                  ...current,
                  [safari.id]: event.target.value,
                }))
                setMessage('')
              }}
              required
              disabled={busy}
            />

            <button type="submit" disabled={busy}>
              {pendingAction?.id === safari.id &&
              pendingAction.type === 'price'
                ? 'Saving price…'
                : 'Save price'}
            </button>
          </form>

          <button
            type="button"
            onClick={() =>
              updatePackage(safari, 'visibility', {
                is_published: !safari.is_published,
              })
            }
            disabled={busy}
          >
            {pendingAction?.id === safari.id &&
            pendingAction.type === 'visibility'
              ? 'Updating visibility…'
              : safari.is_published
                ? 'Hide experience'
                : 'Publish experience'}
          </button>
        </article>
      ))}
    </div>
  )
}

export default AdminPrices