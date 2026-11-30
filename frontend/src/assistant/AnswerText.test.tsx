import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { AnswerText, splitCitations } from './AnswerText'

describe('splitCitations', () => {
  it('separates citation markers from text', () => {
    expect(splitCitations('הסף הוא 50,000 ש״ח [DEP-POLICY v3 §2]. סוף')).toEqual([
      { kind: 'text', text: 'הסף הוא 50,000 ש״ח ' },
      { kind: 'cite', label: 'DEP-POLICY v3 §2' },
      { kind: 'text', text: '. סוף' },
    ])
  })

  it('normalises spacing inside markers and handles text without markers', () => {
    expect(splitCitations('[ DEP-OPS  v1 § 2 ]')).toEqual([{ kind: 'cite', label: 'DEP-OPS v1 §2' }])
    expect(splitCitations('אין מקור')).toEqual([{ kind: 'text', text: 'אין מקור' }])
  })
})

describe('AnswerText', () => {
  it('renders verified and unverified citations differently, isolated left-to-right', () => {
    render(<AnswerText answer="א [DEP-POLICY v3 §2] ב [DEP-POLICY v9 §1]" verified={new Set(['DEP-POLICY v3 §2'])} />)
    const ok = screen.getByText('DEP-POLICY v3 §2')
    const bad = screen.getByText('DEP-POLICY v9 §1')
    expect(ok.tagName).toBe('BDI')
    expect(ok).toHaveAttribute('dir', 'ltr')
    expect(ok).not.toHaveClass('cite-unverified')
    expect(bad).toHaveClass('cite-unverified')
  })
})
