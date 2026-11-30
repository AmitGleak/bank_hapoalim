import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { OutcomeBadge, StatusBadge, outcomeMeta, statusMeta } from './badges'

describe('status badges', () => {
  it.each([
    ['PENDING', 'ממתין', 'neutral'],
    ['PROCESSING', 'בעיבוד', 'info'],
    ['COMPLETED', 'הושלם', 'success'],
    ['REVIEW_REQUIRED', 'נדרשת בדיקה', 'warning'],
    ['FAILED', 'נכשל', 'danger'],
  ])('%s -> %s (%s)', (status, label, tone) => {
    expect(statusMeta(status)).toEqual({ label, tone })
  })

  it('maps import row outcomes', () => {
    expect(outcomeMeta('CONFLICT')).toEqual({ label: 'התנגשות', tone: 'warning' })
    expect(outcomeMeta('INVALID').tone).toBe('danger')
  })

  it('falls back for unknown values', () => {
    expect(statusMeta('SOMETHING')).toEqual({ label: 'SOMETHING', tone: 'neutral' })
  })

  it('renders a spinner only for a live processing status', () => {
    const { container, rerender } = render(<StatusBadge status="PROCESSING" />)
    expect(container.querySelector('.spinner')).not.toBeNull()
    rerender(<StatusBadge status="PROCESSING" live={false} />)
    expect(container.querySelector('.spinner')).toBeNull()
    rerender(<StatusBadge status="COMPLETED" />)
    expect(screen.getByText('הושלם')).toHaveClass('badge-success')
  })

  it('renders outcome badges', () => {
    render(<OutcomeBadge outcome="DUPLICATE" />)
    expect(screen.getByText('כפילות')).toHaveClass('badge-neutral')
  })
})
