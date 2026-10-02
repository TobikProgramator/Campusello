export const money = (amount: number, currency = 'CZK') =>
  new Intl.NumberFormat('cs-CZ', {
    style: 'currency',
    currency,
    maximumFractionDigits: 0,
  }).format(amount)

export function relativeDate(value: string) {
  const date = new Date(`${value}T12:00:00`)
  const today = new Date()
  const current = new Date(today.getFullYear(), today.getMonth(), today.getDate())
  const target = new Date(date.getFullYear(), date.getMonth(), date.getDate())
  const days = Math.round((current.getTime() - target.getTime()) / 86_400_000)
  if (days === 0) return 'Dnes'
  if (days === 1) return 'Včera'
  return new Intl.DateTimeFormat('cs-CZ', { day: 'numeric', month: 'short' }).format(date)
}

export function localIsoDate() {
  const now = new Date()
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
}
