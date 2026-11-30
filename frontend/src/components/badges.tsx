export type Tone = 'neutral' | 'info' | 'success' | 'warning' | 'danger'

export type DepositStatus = 'PENDING' | 'PROCESSING' | 'COMPLETED' | 'REVIEW_REQUIRED' | 'FAILED'
export type RowOutcome = 'ACCEPTED' | 'DUPLICATE' | 'CONFLICT' | 'INVALID'

export const DEPOSIT_STATUSES: DepositStatus[] = ['PENDING', 'PROCESSING', 'COMPLETED', 'REVIEW_REQUIRED', 'FAILED']
export const ROW_OUTCOMES: RowOutcome[] = ['ACCEPTED', 'DUPLICATE', 'CONFLICT', 'INVALID']

const STATUS: Record<DepositStatus, { label: string; tone: Tone }> = {
  PENDING: { label: 'Pending', tone: 'neutral' },
  PROCESSING: { label: 'Processing', tone: 'info' },
  COMPLETED: { label: 'Completed', tone: 'success' },
  REVIEW_REQUIRED: { label: 'Review required', tone: 'warning' },
  FAILED: { label: 'Failed', tone: 'danger' },
}

const OUTCOME: Record<RowOutcome, { label: string; tone: Tone }> = {
  ACCEPTED: { label: 'Accepted', tone: 'success' },
  DUPLICATE: { label: 'Duplicate', tone: 'neutral' },
  CONFLICT: { label: 'Conflict', tone: 'warning' },
  INVALID: { label: 'Invalid', tone: 'danger' },
}

export const TONE_ACCENT: Record<Tone, string> = {
  neutral: 'var(--text-faint)',
  info: 'var(--navy)',
  success: 'var(--success)',
  warning: 'var(--warning)',
  danger: 'var(--primary)',
}

export function statusMeta(status: string): { label: string; tone: Tone } {
  return STATUS[status as DepositStatus] ?? { label: status, tone: 'neutral' }
}

export function outcomeMeta(outcome: string): { label: string; tone: Tone } {
  return OUTCOME[outcome as RowOutcome] ?? { label: outcome, tone: 'neutral' }
}

/** `live`: the badge shows a current status (spinner while processing); false for history entries. */
export function StatusBadge({ status, live = true }: { status: string; live?: boolean }) {
  const { label, tone } = statusMeta(status)
  return (
    <span className={`badge badge-${tone}`}>
      {live && status === 'PROCESSING' && <span className="spinner" aria-hidden />}
      {label}
    </span>
  )
}

export function OutcomeBadge({ outcome }: { outcome: string }) {
  const { label, tone } = outcomeMeta(outcome)
  return <span className={`badge badge-${tone}`}>{label}</span>
}
