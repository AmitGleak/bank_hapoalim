const moneyFormatters = new Map<string, Intl.NumberFormat>()

/** Format an exact decimal string (as sent by the API) without converting through a float. */
export function formatMoney(amount: string, currency: string): string {
  let fmt = moneyFormatters.get(currency)
  if (!fmt) {
    fmt = new Intl.NumberFormat('en-US', { style: 'currency', currency, minimumFractionDigits: 2 })
    moneyFormatters.set(currency, fmt)
  }
  // Intl accepts numeric strings and formats them exactly (Intl.NumberFormat v3).
  return fmt.format(amount as unknown as number)
}

const dateFmt = new Intl.DateTimeFormat('en-GB', { day: '2-digit', month: 'short', year: 'numeric', timeZone: 'UTC' })
const dateTimeFmt = new Intl.DateTimeFormat('en-GB', {
  day: '2-digit',
  month: 'short',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
})

/** `2026-11-23` -> `23 Nov 2026` (calendar date, no timezone shift). */
export function formatDate(isoDate: string): string {
  return dateFmt.format(new Date(`${isoDate.slice(0, 10)}T00:00:00Z`))
}

/** ISO timestamp -> local `30 Nov, 10:29:56`. */
export function formatDateTime(iso: string | null | undefined): string {
  return iso ? dateTimeFmt.format(new Date(iso)) : '—'
}

/** First block of a UUID, enough to tell batches apart on screen. */
export function shortId(uuid: string): string {
  return uuid.split('-')[0]
}

export function plural(n: number, word: string): string {
  return `${n} ${word}${n === 1 ? '' : 's'}`
}
