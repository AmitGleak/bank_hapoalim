import { describe, expect, it } from 'vitest'

import { count, deposits } from '../i18n/he'
import { formatDate, formatMoney, shortId } from './format'

const RLM = '‏'
const NBSP = ' '

describe('format (he-IL)', () => {
  it('formats exact decimal strings as money', () => {
    expect(formatMoney('49999.99', 'ILS')).toBe(`${RLM}49,999.99${NBSP}${RLM}₪`)
    expect(formatMoney('50000.00', 'USD')).toBe(`${RLM}50,000.00${NBSP}${RLM}$`)
    // no float rounding on large exact values
    expect(formatMoney('123456789012.35', 'USD')).toContain('123,456,789,012.35')
  })

  it('formats calendar dates without a timezone shift', () => {
    expect(formatDate('2026-11-23')).toBe('23 בנוב׳ 2026')
  })

  it('shortens batch ids', () => {
    expect(shortId('2cb78590-5cb3-4308-b2e8-333a570b51f4')).toBe('2cb78590')
  })

  it('uses Hebrew singular and plural forms', () => {
    expect(deposits(1)).toBe('הפקדה אחת')
    expect(deposits(4)).toBe('4 הפקדות')
    expect(count(0, 'שורה אחת', 'שורות')).toBe('0 שורות')
  })
})
