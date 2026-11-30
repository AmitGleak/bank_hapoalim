import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { OutcomeBadge, StatusBadge, outcomeMeta, statusMeta } from './badges'

describe('status badges', () => {
  it.each([
    ['PENDING', 'Pending', 'neutral'],
    ['PROCESSING', 'Processing', 'info'],
    ['COMPLETED', 'Completed', 'success'],
    ['REVIEW_REQUIRED', 'Review required', 'warning'],
    ['FAILED', 'Failed', 'danger'],
  ])('%s -> %s (%s)', (status, label, tone) => {
    expect(statusMeta(status)).toEqual({ label, tone })
  })

  it('maps import row outcomes', () => {
    expect(outcomeMeta('CONFLICT').tone).toBe('warning')
    expect(outcomeMeta('INVALID').tone).toBe('danger')
  })

  it('falls back for unknown values', () => {
    expect(statusMeta('SOMETHING')).toEqual({ label: 'SOMETHING', tone: 'neutral' })
  })

  it('renders a spinner only while processing', () => {
    const { container, rerender } = render(<StatusBadge status="PROCESSING" />)
    expect(container.querySelector('.spinner')).not.toBeNull()
    rerender(<StatusBadge status="COMPLETED" />)
    expect(container.querySelector('.spinner')).toBeNull()
    expect(screen.getByText('Completed')).toHaveClass('badge-success')
  })

  it('renders outcome badges', () => {
    render(<OutcomeBadge outcome="DUPLICATE" />)
    expect(screen.getByText('Duplicate')).toHaveClass('badge-neutral')
  })
})
