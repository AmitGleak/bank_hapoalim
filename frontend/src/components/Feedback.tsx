import { ApiError } from '../api/client'
import { t } from '../i18n/he'

export function Loading({ label = t.loading }: { label?: string }) {
  return (
    <div className="empty">
      <span className="spinner" aria-hidden /> {label}
    </div>
  )
}

export function EmptyState({ children }: { children: React.ReactNode }) {
  return <div className="empty">{children}</div>
}

export function ErrorAlert({ error, notFound }: { error: unknown; notFound?: string }) {
  const message =
    error instanceof ApiError && error.status === 404 && notFound ? notFound : (error as Error)?.message ?? t.requestFailed(0)
  return (
    <div className="alert alert-error" role="alert">
      {message}
    </div>
  )
}
