import { describe, expect, it } from 'vitest'

import { formatDate, formatMoney, plural, shortId } from './format'

describe('format', () => {
  it('formats exact decimal strings as money', () => {
    expect(formatMoney('49999.99', 'ILS')).toBe('₪49,999.99')
    expect(formatMoney('50000.00', 'USD')).toBe('$50,000.00')
    // no float rounding on large exact values
    expect(formatMoney('123456789012.35', 'USD')).toBe('$123,456,789,012.35')
  })

  it('formats calendar dates without a timezone shift', () => {
    expect(formatDate('2026-11-23')).toBe('23 Nov 2026')
  })

  it('shortens batch ids and pluralises', () => {
    expect(shortId('2cb78590-5cb3-4308-b2e8-333a570b51f4')).toBe('2cb78590')
    expect(plural(1, 'deposit')).toBe('1 deposit')
    expect(plural(4, 'deposit')).toBe('4 deposits')
  })
})
