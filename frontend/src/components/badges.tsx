import { OUTCOME_LABELS, STATUS_LABELS } from '../i18n/he'

export type Tone = 'neutral' | 'info' | 'success' | 'warning' | 'danger'

export type DepositStatus = 'PENDING' | 'PROCESSING' | 'COMPLETED' | 'REVIEW_REQUIRED' | 'FAILED'
export type RowOutcome = 'ACCEPTED' | 'DUPLICATE' | 'CONFLICT' | 'INVALID'

export const DEPOSIT_STATUSES: DepositStatus[] = ['PENDING', 'PROCESSING', 'COMPLETED', 'REVIEW_REQUIRED', 'FAILED']
export const ROW_OUTCOMES: RowOutcome[] = ['ACCEPTED', 'DUPLICATE', 'CONFLICT', 'INVALID']

const STATUS_TONE: Record<DepositStatus, Tone> = {
  PENDING: 'neutral',
  PROCESSING: 'info',
  COMPLETED: 'success',
  REVIEW_REQUIRED: 'warning',
  FAILED: 'danger',
}

const OUTCOME_TONE: Record<RowOutcome, Tone> = {
  ACCEPTED: 'success',
  DUPLICATE: 'neutral',
  CONFLICT: 'warning',
  INVALID: 'danger',
}

export const TONE_ACCENT: Record<Tone, string> = {
  neutral: 'var(--text-faint)',
  info: 'var(--navy)',
  success: 'var(--success)',
  warning: 'var(--warning)',
  danger: 'var(--primary)',
}

export function statusMeta(status: string): { label: string; tone: Tone } {
  return { label: STATUS_LABELS[status] ?? status, tone: STATUS_TONE[status as DepositStatus] ?? 'neutral' }
}

export function outcomeMeta(outcome: string): { label: string; tone: Tone } {
  return { label: OUTCOME_LABELS[outcome] ?? outcome, tone: OUTCOME_TONE[outcome as RowOutcome] ?? 'neutral' }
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
