const pricingLabels = {
  per_person: 'per person',
  per_group: 'per group',
  per_person_sharing: 'per person sharing a room',
}

export function safariPrice(safari) {
  const amount = Number(safari.price)
  if (safari.price == null || safari.price === '' || !Number.isFinite(amount) || amount <= 0) {
    return 'Price to be confirmed'
  }
  try {
    const price = new Intl.NumberFormat('en-KE', {
      style: 'currency', currency: safari.currency,
    }).format(amount)
    return `${price} ${pricingLabels[safari.pricing_basis] || 'with pricing basis to be confirmed'}`
  } catch {
    return 'Price to be confirmed'
  }
}
