import { useEffect, useState } from 'react'
import adminRequest from './lib/adminRequest.js'
import ExperienceCard from './ExperienceCard.jsx'
import { safariPrice } from './lib/safariPrice.js'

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

function AdminPrices() {
  const [safaris, setSafaris] = useState([])
  const [draftName, setDraftName] = useState('')
  const [selectedId, setSelectedId] = useState(null)
  const [revision, setRevision] = useState(0)
  const [preview, setPreview] = useState(false)
  const [createUncertain, setCreateUncertain] = useState(false)
  const [prices, setPrices] = useState({})
  const [details, setDetails] = useState({})
  const [loading, setLoading] = useState(true)
  const [pendingAction, setPendingAction] = useState(null)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort('timeout'), 20000)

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
        setSelectedId(current => result.safaris.some(item => item.id === current) ? current : result.safaris[0]?.id ?? null)
        setCreateUncertain(false)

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
        if (!controller.signal.aborted || controller.signal.reason === 'timeout') {
          setError(
            controller.signal.reason === 'timeout' ? 'Experiences are taking longer to load. Retry the catalogue.' : err instanceof TypeError
              ? 'Unable to connect. Retry the catalogue.'
              : err.message,
          )
        }
      } finally {
        clearTimeout(timer)
        if (!controller.signal.aborted || controller.signal.reason === 'timeout') {
          setLoading(false)
        }
      }
    }

    loadExperiences()

    return () => { clearTimeout(timer); controller.abort() }
  }, [revision])

  async function createDraft(event) {
    event.preventDefault()
    if (pendingAction !== null || createUncertain) return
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
      setSelectedId(created.id)
      setPreview(false)
      setMessage(`Hidden draft created for ${created.name}. Complete its details and price before publishing.`)
    } catch (err) {
      setCreateUncertain(true)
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
  const selected = safaris.find(item => item.id === selectedId)
  const selectedDetails = selected ? details[selected.id] : null
  const detailsDirty = Boolean(selected && JSON.stringify(selectedDetails) !== JSON.stringify(getDetails(selected)))
  const priceDirty = Boolean(selected && String(prices[selected.id] ?? '') !== String(selected.price ?? ''))
  const publishReady = selected && Number(selected.price) > 0 && detailFields.every(field => {
    const value = String(selected[field.name] ?? '').trim()
    return value && (!field.minLength || value.length >= field.minLength) && (!field.maxLength || value.length <= field.maxLength) && (!field.options || field.options.some(([option]) => option === value))
  })
  function reload() {
    const hasUnsaved = safaris.some(item => JSON.stringify(details[item.id]) !== JSON.stringify(getDetails(item)) || String(prices[item.id] ?? '') !== String(item.price ?? ''))
    if (hasUnsaved && !window.confirm('Reload the catalogue and discard unsaved edits?')) return
    setLoading(true); setError(''); setMessage(''); setRevision(value => value + 1)
  }
  function selectExperience(id) { setSelectedId(id); setPreview(false); setMessage('') }
  const groups = [[true, 'Published on public site'], [false, 'Admin hidden drafts']]

  return <section className="admin-prices catalogue-workspace" aria-labelledby="catalogue-heading">
    <div className="admin-page-heading"><div><p className="coast-eyebrow">Experiences & pricing</p><h2 id="catalogue-heading">Catalogue & hidden drafts</h2><p>Changes save to the catalogue. Hidden drafts stay off the public site.</p></div><button type="button" disabled={busy || loading} onClick={reload}>Reload catalogue</button></div>
    {loading && <p role="status">Loading experiences…</p>}
    {error && <div role="alert"><p>{error}</p>{!loading && <button type="button" disabled={busy} onClick={reload}>Retry catalogue</button>}</div>}
    {message && <p role="status" className="catalogue-notice">{message}</p>}
    <div className="catalogue-columns">
      <aside className="catalogue-list" aria-label="Experience catalogue">
        {groups.map(([published, title]) => <section className="catalogue-group" key={title} aria-label={title}>
          <h3>{title} <span>({safaris.filter(item => item.is_published === published).length})</span></h3>
          {safaris.filter(item => item.is_published === published).map(item => <button type="button" key={item.id} disabled={busy || loading} aria-pressed={selectedId === item.id} onClick={() => selectExperience(item.id)}><span>{item.name}</span><small>{safariPrice(item)}</small></button>)}
          {!loading && !safaris.some(item => item.is_published === published) && <p className="catalogue-list-empty">{published ? 'No published experiences.' : 'No hidden drafts.'}</p>}
        </section>)}
        <form className="catalogue-create" onSubmit={createDraft}>
          <h3>Add experience</h3><p>Start with a name. Complete the saved details and price before publishing.</p>
          <label htmlFor="draft-name">New experience name</label><input id="draft-name" value={draftName} onChange={event => setDraftName(event.target.value)} required minLength={2} maxLength={200} disabled={busy || loading || createUncertain} />
          <button type="submit" disabled={busy || loading || createUncertain}>{pendingAction?.type === 'create' ? 'Creating draft…' : 'Create hidden draft'}</button>
          {createUncertain && <p>Check the catalogue after reloading before creating another draft.</p>}
        </form>
      </aside>
      {selected ? <article className="catalogue-editor" aria-labelledby="experience-editor-heading">
        <p className={`catalogue-visibility ${selected.is_published ? 'is-published' : ''}`}>{selected.is_published ? 'Published on public site' : 'Admin hidden draft'}</p>
        <h3 id="experience-editor-heading">Edit: {selected.name}</h3>
        <p className="catalogue-record">Experience #{selected.id}. {detailsDirty || priceDirty ? 'Unsaved changes' : 'Saved record'}</p>
        <div className="catalogue-tabs" role="group" aria-label="Editor view"><button type="button" aria-pressed={!preview} onClick={() => setPreview(false)}>Edit experience</button><button type="button" aria-pressed={preview} onClick={() => setPreview(true)}>Preview public card</button></div>
        {preview ? <div className="catalogue-preview coast-main"><p>This preview includes unsaved edits. Save changes before checking the public catalogue.</p><ExperienceCard safari={{...selected,...selectedDetails,price:prices[selected.id] || null}} />{selected.is_published && <a href={`/experience?id=${selected.id}`} target="_blank" rel="noopener noreferrer">Open saved public experience ↗</a>}</div> : <>
          <form className="catalogue-details" onSubmit={event => saveDetails(event, selected)}>
            <fieldset disabled={busy || loading}><legend>Experience details</legend>
            {detailFields.map(field => <div className={`admin-field${field.multiline ? ' catalogue-full-width' : ''}`} key={field.name}>
              <label htmlFor={`${field.name}-${selected.id}`}>{field.label}{field.multiline ? ' (public copy)' : ''}</label>
              {field.options ? <select id={`${field.name}-${selected.id}`} value={selectedDetails?.[field.name] ?? ''} onChange={event => changeDetail(selected.id, field.name, event.target.value)} required><option value="" disabled>Select an option</option>{field.options.map(([value,label])=><option key={value} value={value}>{label}</option>)}</select>
                : field.multiline ? <textarea id={`${field.name}-${selected.id}`} rows={5} minLength={field.minLength} maxLength={field.maxLength} value={selectedDetails?.[field.name] ?? ''} onChange={event => changeDetail(selected.id,field.name,event.target.value)} required />
                : <input id={`${field.name}-${selected.id}`} minLength={field.minLength} maxLength={field.maxLength} value={selectedDetails?.[field.name] ?? ''} onChange={event => changeDetail(selected.id,field.name,event.target.value)} required />}
            </div>)}
            <p className="catalogue-full-width catalogue-help">One description appears on the public card and experience page. Save details and price separately.</p>
            <button type="submit" disabled={!detailsDirty}>{pendingAction?.id === selected.id && pendingAction.type === 'details' ? 'Saving details…' : 'Save details'}</button>
            </fieldset>
          </form>
          <form className="catalogue-price" onSubmit={event => savePrice(event,selected)}><p>Current price: {selected.price == null ? 'Not set' : safariPrice(selected)}</p><div className="catalogue-price-controls"><div className="admin-field"><label htmlFor={`price-${selected.id}`}>New price in {selected.currency}</label><input id={`price-${selected.id}`} type="number" min="0.01" max="9999999999.99" step="0.01" value={prices[selected.id] ?? ''} onChange={event=>{setPrices(current=>({...current,[selected.id]:event.target.value}));setMessage('')}} required disabled={busy || loading}/></div><button type="submit" disabled={busy || loading || !priceDirty}>{pendingAction?.id === selected.id && pendingAction.type === 'price' ? 'Saving price…' : 'Save price'}</button></div></form>
        </>}
        <div className="catalogue-publication"><p>{selected.is_published ? 'Published edits appear on the public site after saving.' : publishReady ? 'Saved details and price are complete. Publish when ready.' : 'Complete and save all details and a positive price before publishing.'}</p>
          {(detailsDirty || priceDirty) && !selected.is_published && <p>Save your edits before publishing.</p>}
          <button type="button" disabled={busy || loading || (!selected.is_published && (!publishReady || detailsDirty || priceDirty))} onClick={()=>updatePackage(selected,'visibility',{is_published:!selected.is_published})}>{pendingAction?.id === selected.id && pendingAction.type === 'visibility' ? 'Updating visibility…' : selected.is_published ? 'Hide experience' : 'Publish to catalogue'}</button>
        </div>
      </article> : <div className="catalogue-editor catalogue-editor-empty"><h3>{loading ? 'Loading your catalogue' : 'Choose an experience'}</h3><p>Select a published experience or create a hidden draft to begin.</p></div>}
    </div>
  </section>
}
export default AdminPrices
